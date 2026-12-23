"""Email (SMTP), emailed summaries, Daily Highlights, and exports (PDF, DOCX, Markdown, text, subtitles, ZIP)."""
from __future__ import annotations

import asyncio
import html
import io
import json
import re
import shutil
import smtplib
import ssl
import time
import zipfile
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response

from . import ai
from .features import (action_items, is_processed, load, mark_processed, now_iso, set_setting, start_job,
                       summaries_meta, ts, user_settings)
from .main import (DATA_DIR, INDEX, all_users, db, entry_or_404, find_audio, get_user, json_body, log,
                   require_admin, require_user, setting)

router = APIRouter()

# ---------------------------------------------------------------- markdown → html (for emails)
def md_to_html(md: str) -> str:
    out, in_list = [], False

    def inline(s: str) -> str:
        s = html.escape(s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        return re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*", r"<em>\1</em>", s)

    for raw in (md or "").splitlines():
        line = raw.rstrip()
        m_list = re.match(r"^\s*[-*] (\[( |x|X)\] )?(.*)", line)
        if not m_list and in_list:
            out.append("</ul>")
            in_list = False
        if m := re.match(r"^(#{1,4}) (.*)", line):
            lvl = min(len(m.group(1)) + 1, 4)
            out.append(f'<h{lvl} style="margin:20px 0 8px;font-family:Georgia,serif">{inline(m.group(2))}</h{lvl}>')
        elif m_list:
            if not in_list:
                out.append('<ul style="padding-left:20px;margin:0 0 12px">')
                in_list = True
            box = ("☑ " if m_list.group(2) in ("x", "X") else "☐ ") if m_list.group(1) else ""
            out.append(f'<li style="margin:4px 0">{box}{inline(m_list.group(3))}</li>')
        elif line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            out.append("<div style=\"font-family:monospace;font-size:13px\">" + " · ".join(inline(c) for c in cells) + "</div>")
        elif line.strip():
            out.append(f'<p style="margin:0 0 12px;line-height:1.55">{inline(line)}</p>')
    if in_list:
        out.append("</ul>")
    return "\n".join(out)

# ---------------------------------------------------------------- SMTP
def smtp_config() -> dict:
    return json.loads(setting("smtp") or "{}")


def public_url() -> str:
    return (setting("public_url") or "").rstrip("/")


def send_email_sync(to: str, subject: str, html_body: str, text_body: str):
    cfg = smtp_config()
    if not cfg.get("host"):
        raise HTTPException(400, "Email isn't set up. An admin can add an SMTP server in Settings → Email server.")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.get("from_addr") or cfg.get("username")
    msg["To"] = to
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype="html")
    port = int(cfg.get("port") or (465 if cfg.get("security") == "ssl" else 587))
    ctx = ssl.create_default_context()
    try:
        if cfg.get("security") == "ssl":
            server = smtplib.SMTP_SSL(cfg["host"], port, context=ctx, timeout=30)
        else:
            server = smtplib.SMTP(cfg["host"], port, timeout=30)
            if cfg.get("security", "starttls") == "starttls":
                server.starttls(context=ctx)
        with server:
            if cfg.get("username"):
                server.login(cfg["username"], cfg.get("password") or "")
            server.send_message(msg)
    except smtplib.SMTPException as e:
        raise HTTPException(502, f"The mail server refused: {e}")
    except OSError as e:
        raise HTTPException(502, f"Couldn't reach the mail server {cfg['host']}:{port}: {e}")


async def send_email(to: str, subject: str, html_body: str, text_body: str):
    await asyncio.to_thread(send_email_sync, to, subject, html_body, text_body)


def email_shell(title: str, sub: str, body_html: str, link: str | None) -> str:
    btn = (f'<p style="margin:24px 0"><a href="{html.escape(link)}" style="background:#d2461f;color:#fff;'
           f'padding:10px 18px;border-radius:8px;text-decoration:none;font-weight:600">Open in Pocket Library</a></p>'
           if link else "")
    return f"""<!doctype html><html><body style="margin:0;background:#f4f1ea;padding:24px 12px">
<div style="max-width:640px;margin:0 auto;background:#fbf9f4;border:1px solid #e2ddd0;border-radius:14px;padding:28px;
font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:#1d1b16;font-size:15px">
<div style="font:12px monospace;color:#8f8977;margin-bottom:6px">{html.escape(sub)}</div>
<h1 style="font-family:Georgia,serif;font-weight:500;font-size:26px;margin:0 0 18px">{html.escape(title)}</h1>
{body_html}{btn}</div></body></html>"""


@router.get("/api/admin/email")
async def api_admin_email(request: Request):
    require_admin(request)
    cfg = smtp_config()
    from .automations import vault_dir
    return {**{k: cfg.get(k, "") for k in ("host", "port", "security", "username", "from_addr")},
            "password_set": bool(cfg.get("password")), "public_url": public_url(),
            "vault_dir": str(vault_dir() or "")}


@router.put("/api/admin/email")
async def api_admin_email_save(request: Request):
    require_admin(request)
    body = await json_body(request)
    cfg = smtp_config()
    for k in ("host", "port", "security", "username", "from_addr"):
        if k in body:
            cfg[k] = str(body[k] or "").strip()
    if body.get("password"):
        cfg["password"] = body["password"]
    if cfg.get("security") not in ("starttls", "ssl", "none"):
        cfg["security"] = "starttls"
    set_setting("smtp", json.dumps(cfg))
    if "public_url" in body:
        set_setting("public_url", str(body["public_url"] or "").strip().rstrip("/"))
    if "vault_dir" in body:
        set_setting("vault_dir", str(body["vault_dir"] or "").strip())
    return await api_admin_email(request)


@router.post("/api/email/test")
async def api_email_test(request: Request):
    u = require_user(request)
    to = (await json_body(request)).get("to") or user_settings(u["id"])["email"]
    if not to:
        raise HTTPException(400, "Add your email address first")
    await send_email(to, "Pocket Library test email",
                     email_shell("Email works", "pocket-sync", "<p>Summaries and Daily Highlights will arrive like this.</p>",
                                 public_url() or None), "Email works. Summaries and Daily Highlights will arrive like this.")
    return {"ok": True}

# ---------------------------------------------------------------- emailed summaries
def best_summary(folder: Path, prefer: list[str]) -> tuple[str, str] | None:
    meta = summaries_meta(folder)
    for tid in prefer:
        if tid and (folder / "summaries" / f"{tid}.md").exists():
            return meta.get(tid, {}).get("name", "Summary"), (folder / "summaries" / f"{tid}.md").read_text(encoding="utf-8")
    p = folder / "summary.md"
    if p.exists() and p.read_text(encoding="utf-8").strip():
        lines = p.read_text(encoding="utf-8").splitlines()
        return "Summary", "\n".join(lines[1:] if lines and lines[0].startswith("# ") else lines)
    return None


async def maybe_email_summary(uid: int, rec_id: str):
    s = user_settings(uid)
    if not (s["email_summaries"] and s["email"] and smtp_config().get("host")) or is_processed(uid, rec_id, "email"):
        return
    u = get_user(uid)
    e, folder, rec, segs = load(u, rec_id)
    wanted = [s["email_template"], s["auto_template"]]
    got = best_summary(folder, wanted)
    # wait for the template summary if one is being generated automatically
    if not got or (s["auto_template"] and not (folder / "summaries" / f"{s['auto_template']}.md").exists()
                   and ai.available("summaries")):
        return
    name, md = got
    items = action_items(folder, rec, uid=uid, rec_id=rec_id)
    body = md_to_html(md)
    if items and "action item" not in md.lower():
        body += md_to_html("## Action items\n" + "\n".join(f"- [ ] {i['text']}" for i in items))
    when = (e.get("recording_at") or "")[:16].replace("T", " ")
    sub = f"{when} · {round((e.get('duration') or 0) / 60)} min" + (f" · {', '.join(e['speakers'][:4])}" if e["speakers"] else "")
    link = f"{public_url()}/#{rec_id}" if public_url() else None
    mark_processed(uid, rec_id, "email")
    try:
        await send_email(s["email"], f"Summary: {e['title']}", email_shell(e["title"], sub, body, link),
                         f"{e['title']}\n{sub}\n\n{md}\n" + (f"\nOpen: {link}\n" if link else ""))
        log.info("[%s] emailed summary of %s", u["username"], rec_id)
    except Exception as ex:
        with db() as c:  # allow a retry on the next sync
            c.execute("DELETE FROM processed WHERE user_id=? AND rec_id=? AND kind='email'", (uid, rec_id))
        log.warning("[%s] summary email failed: %s", u["username"], getattr(ex, "detail", ex))

# ---------------------------------------------------------------- Daily Highlights
def local_day(iso: str, tz: ZoneInfo) -> str:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(tz).strftime("%Y-%m-%d")
    except Exception:
        return ""


def recordings_on(uid: int, day: str, tz: ZoneInfo) -> list[dict]:
    return sorted([e for (u_, _), e in INDEX.items() if u_ == uid and local_day(e.get("recording_at") or "", tz) == day],
                  key=lambda e: e.get("recording_at") or "")


async def run_highlights(uid: int, day: str | None, job: dict | None = None, email: bool | None = None) -> dict:
    s = user_settings(uid)
    tz = ZoneInfo(s["timezone"])
    day = day or datetime.now(tz).strftime("%Y-%m-%d")
    recs = recordings_on(uid, day, tz)
    u = get_user(uid)
    if not recs:
        content = "No recordings on this day."
    else:
        parts = []
        budget = ai.context_chars("highlights") // max(1, len(recs))
        for e in recs:
            _, folder, rec, segs = load(u, e["id"])
            got = best_summary(folder, [s["auto_template"]])
            body = got[1] if got else " ".join(x["text"] for x in segs)
            items = action_items(folder, rec, uid=uid, rec_id=e["id"])
            when = datetime.fromisoformat((e["recording_at"] or "").replace("Z", "+00:00")).astimezone(tz).strftime("%H:%M")
            parts.append(f"### {e['title']} ({when}, {round((e.get('duration') or 0) / 60)} min, id {e['id']})\n"
                         f"Speakers: {', '.join(e['speakers']) or 'unknown'}\n{body[:budget]}\n"
                         + ("Action items: " + "; ".join(i["text"] for i in items) if items else ""))
        if job:
            job["progress"] = f"Writing highlights from {len(recs)} recordings…"
        content = await ai.generate("highlights", (
            f"Write the user's Daily Highlights for {day} from their recordings below. Structure:\n"
            "A 2-3 sentence overview of the day, then ## Highlights (one bullet per recording: **title** — the gist), "
            "## Decisions, ## Action items (checklist with owners), ## People you talked to, ## Follow up tomorrow. "
            "Skip empty sections. Be brief and concrete; only use what's in the material.\n\n" + "\n\n".join(parts)),
            "You write short, useful end-of-day digests.")
    with db() as c:
        c.execute("INSERT OR REPLACE INTO highlights VALUES (?,?,?,?,?)",
                  (uid, day, content.strip(), json.dumps([e["id"] for e in recs]), now_iso()))
    send = s["highlights_email"] if email is None else email
    if recs and send and s["email"] and smtp_config().get("host"):
        try:
            link = public_url() or None
            await send_email(s["email"], f"Daily Highlights · {day}",
                             email_shell("Daily Highlights", f"{day} · {len(recs)} recording{'s' if len(recs) != 1 else ''}",
                                         md_to_html(content), link), content)
        except Exception as ex:
            log.warning("[%s] highlights email failed: %s", u["username"], getattr(ex, "detail", ex))
    from .automations import fire_webhooks
    try:
        await fire_webhooks(uid, "highlights.created", {"day": day, "recordings": [e["id"] for e in recs], "content": content.strip()})
    except Exception:
        pass
    return {"day": day, "content": content.strip(), "recordings": [e["id"] for e in recs]}


@router.get("/api/highlights")
async def api_highlights(request: Request):
    u = require_user(request)
    with db() as c:
        rows = c.execute("SELECT day, content, recordings, created_at FROM highlights WHERE user_id=? ORDER BY day DESC LIMIT 60",
                         (u["id"],)).fetchall()
    return {"days": [{"day": r["day"], "content": r["content"], "recordings": json.loads(r["recordings"] or "[]"),
                      "created_at": r["created_at"]} for r in rows],
            "ai_available": ai.available("highlights"), "settings": {k: user_settings(u["id"])[k] for k in
                                                                    ("highlights_enabled", "highlights_hour", "timezone")}}


@router.post("/api/highlights")
async def api_highlights_make(request: Request):
    u = require_user(request)
    body = await json_body(request)
    day = body.get("day") or None
    if day and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        raise HTTPException(400, "day must be YYYY-MM-DD")
    if not ai.available("highlights"):
        raise HTTPException(400, "No AI is configured. An admin can set one up in Settings → AI.")
    return start_job(u["id"], "highlights", lambda job: run_highlights(u["id"], day, job, email=bool(body.get("email"))))


_running_highlights: set = set()
_failed_highlights: dict[tuple, float] = {}


async def scheduler():
    """Every minute: produce Daily Highlights for users at their chosen local hour; tidy old exports."""
    while True:
        try:
            t_now = time.time()
            # Prune stale failure cooldowns so memory never grows unbounded
            for k in [k for k, ts_ in list(_failed_highlights.items()) if t_now - ts_ > 3600]:
                _failed_highlights.pop(k, None)
            for u in all_users():
                s = user_settings(u["id"])
                if not s["highlights_enabled"] or not ai.available("highlights"):
                    continue
                try:
                    tz = ZoneInfo(s["timezone"])
                except Exception:
                    continue
                now = datetime.now(tz)
                day = now.strftime("%Y-%m-%d")
                key = (u["id"], day)
                if now.hour != int(s["highlights_hour"]) or key in _running_highlights:
                    continue
                if t_now - _failed_highlights.get(key, 0.0) < 900:  # retry failed highlights after 15 min
                    continue
                with db() as c:
                    if c.execute("SELECT 1 FROM highlights WHERE user_id=? AND day=?", (u["id"], day)).fetchone():
                        continue
                _running_highlights.add(key)
                try:
                    await run_highlights(u["id"], day)
                    _failed_highlights.pop(key, None)
                    log.info("[%s] Daily Highlights for %s done", u["username"], day)
                except Exception as ex:
                    _failed_highlights[key] = time.time()
                    log.warning("[%s] Daily Highlights failed: %s", u["username"], getattr(ex, "detail", ex))
                finally:
                    _running_highlights.discard(key)
            from .trash import purge_expired
            purge_expired()
            from .oauth import prune_stale_clients
            prune_stale_clients()
            exp = DATA_DIR / "exports"
            if exp.is_dir():
                for f in exp.glob("*/*.zip"):
                    if time.time() - f.stat().st_mtime > 86400:
                        f.unlink(missing_ok=True)
        except Exception:
            log.exception("scheduler pass failed")
        await asyncio.sleep(60)

# ---------------------------------------------------------------- exports
def export_doc(u: dict, rec_id: str, summary: str = "auto", transcript: bool = True) -> dict:
    e, folder, rec, segs = load(u, rec_id)
    meta = summaries_meta(folder)
    s_name, s_md = None, None
    if summary == "auto":
        got = best_summary(folder, sorted(meta, key=lambda t: meta[t].get("created_at", ""), reverse=True))
        s_name, s_md = got if got else (None, None)
    elif summary not in ("none", ""):
        got = best_summary(folder, [summary]) if summary != "pocket" else best_summary(folder, [])
        s_name, s_md = got if got else (None, None)
    when = (e.get("recording_at") or "")[:16].replace("T", " ")
    return {"title": e["title"], "meta": [x for x in [when, f"{round((e.get('duration') or 0) / 60)} min",
                                                       ", ".join(e["speakers"]) if e["speakers"] else ""] if x],
            "summary_name": s_name, "summary_md": (s_md or "").strip(), "actions": action_items(folder, rec, uid=u["id"], rec_id=rec_id),
            "segments": segs if transcript else [], "folder": folder}


def grouped(segs: list[dict]):
    out = []
    for s in segs:
        if out and out[-1]["speaker"] == s["speaker"]:
            out[-1]["text"] += " " + s["text"]
        else:
            out.append({"speaker": s["speaker"], "start": s["start"], "text": s["text"]})
    return out


def to_markdown(d: dict) -> str:
    parts = [f"# {d['title']}", "", " · ".join(d["meta"]), ""]
    if d["summary_md"]:
        parts += [f"## {d['summary_name'] or 'Summary'}", "", d["summary_md"], ""]
    if d["actions"] and "action item" not in d["summary_md"].lower():
        parts += ["## Action items", ""] + [f"- [{'x' if a['done'] else ' '}] {a['text']}" for a in d["actions"]] + [""]
    if d["segments"]:
        parts += ["## Transcript", ""]
        for g in grouped(d["segments"]):
            parts += [f"**{g['speaker']}** [{ts(g['start'])}]  ", g["text"], ""]
    return "\n".join(parts).rstrip() + "\n"


def to_text(d: dict) -> str:
    md = to_markdown(d)
    md = re.sub(r"^#+ ", "", md, flags=re.M)
    return re.sub(r"\*\*(.+?)\*\*", r"\1", md).replace("  \n", "\n")


def _srt_time(sec: float, sep=",") -> str:
    ms = int(round(sec * 1000))
    return f"{ms // 3600000:02d}:{ms % 3600000 // 60000:02d}:{ms % 60000 // 1000:02d}{sep}{ms % 1000:03d}"


def to_srt(d: dict, vtt: bool = False) -> str:
    out = ["WEBVTT", ""] if vtt else []
    for i, s in enumerate(d["segments"], 1):
        end = s["end"] if s["end"] > s["start"] else s["start"] + 3
        if not vtt:
            out.append(str(i))
        out += [f"{_srt_time(s['start'], '.' if vtt else ',')} --> {_srt_time(end, '.' if vtt else ',')}",
                f"{s['speaker']}: {s['text']}", ""]
    return "\n".join(out)


FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")


def to_pdf(d: dict) -> bytes:
    from fpdf import FPDF

    pdf = FPDF(format="Letter")
    pdf.set_margins(20, 18, 20)
    pdf.set_auto_page_break(True, 18)
    unicode_ok = (FONT_DIR / "DejaVuSans.ttf").exists()
    if unicode_ok:
        pdf.add_font("Body", "", str(FONT_DIR / "DejaVuSans.ttf"))
        pdf.add_font("Body", "B", str(FONT_DIR / "DejaVuSans-Bold.ttf"))
        font = "Body"
    else:
        font = "Helvetica"

    def t(s: str) -> str:
        return s if unicode_ok else s.encode("latin-1", "replace").decode("latin-1")

    pdf.add_page()
    w = pdf.epw
    pdf.set_font(font, "B", 19)
    pdf.multi_cell(w, 9, t(d["title"]), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(font, "", 9.5)
    pdf.set_text_color(110, 104, 90)
    pdf.multi_cell(w, 6, t(" · ".join(d["meta"])), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(29, 27, 22)
    pdf.ln(3)

    def heading(text, size=13):
        pdf.ln(3)
        pdf.set_font(font, "B", size)
        pdf.multi_cell(w, 7, t(text), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)

    def para(text, size=10.5, indent=0, bullet=""):
        pdf.set_font(font, "", size)
        pdf.set_x(pdf.l_margin + indent)
        pdf.multi_cell(w - indent, 5.6, t(bullet + text), markdown=True, new_x="LMARGIN", new_y="NEXT")

    def render_md(md: str):
        for line in md.splitlines():
            line = line.rstrip()
            if not line.strip():
                pdf.ln(2)
            elif m := re.match(r"^(#{1,4}) (.*)", line):
                heading(m.group(2), 12.5 if len(m.group(1)) <= 2 else 11.5)
            elif m := re.match(r"^\s*[-*] \[( |x|X)\] (.*)", line):
                para(m.group(2), indent=4, bullet=("☑ " if m.group(1).lower() == "x" else "☐ ") if unicode_ok else "- ")
            elif m := re.match(r"^(\s*)[-*] (.*)", line):
                para(m.group(2), indent=4 + min(len(m.group(1)), 8), bullet="• " if unicode_ok else "- ")
            elif line.startswith("|"):
                cells = [c.strip() for c in line.strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    para("   ·   ".join(cells), size=9.5)
            else:
                para(line)

    if d["summary_md"]:
        heading(d["summary_name"] or "Summary", 14)
        render_md(d["summary_md"])
    if d["actions"] and "action item" not in d["summary_md"].lower():
        heading("Action items", 14)
        for a in d["actions"]:
            para(a["text"], indent=4, bullet=("☑ " if a["done"] else "☐ ") if unicode_ok else "- ")
    if d["segments"]:
        heading("Transcript", 14)
        for g in grouped(d["segments"]):
            pdf.set_font(font, "B", 10)
            pdf.multi_cell(w, 5.5, t(f"{g['speaker']}  [{ts(g['start'])}]"), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font(font, "", 10.5)
            pdf.multi_cell(w, 5.6, t(g["text"]), new_x="LMARGIN", new_y="NEXT")
            pdf.ln(2)
    return bytes(pdf.output())


def to_docx(d: dict) -> bytes:
    from docx import Document
    from docx.shared import Pt, RGBColor

    doc = Document()
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(d["title"], 0)
    p = doc.add_paragraph(" · ".join(d["meta"]))
    p.runs[0].font.color.rgb = RGBColor(0x6E, 0x68, 0x5A)

    def runs(par, text):
        for i, chunk in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
            if chunk:
                par.add_run(chunk).bold = bool(i % 2)

    def render_md(md):
        for line in md.splitlines():
            line = line.rstrip()
            if not line.strip():
                continue
            if m := re.match(r"^(#{1,4}) (.*)", line):
                doc.add_heading(m.group(2), min(len(m.group(1)) + 1, 4))
            elif m := re.match(r"^\s*[-*] \[( |x|X)\] (.*)", line):
                runs(doc.add_paragraph(style="List Bullet"), ("☑ " if m.group(1).lower() == "x" else "☐ ") + m.group(2))
            elif m := re.match(r"^\s*[-*] (.*)", line):
                runs(doc.add_paragraph(style="List Bullet"), m.group(1))
            elif line.startswith("|"):
                cells = [c.strip() for c in line.strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                    runs(doc.add_paragraph(), "   ·   ".join(cells))
            else:
                runs(doc.add_paragraph(), line)

    if d["summary_md"]:
        doc.add_heading(d["summary_name"] or "Summary", 1)
        render_md(d["summary_md"])
    if d["actions"] and "action item" not in d["summary_md"].lower():
        doc.add_heading("Action items", 1)
        for a in d["actions"]:
            doc.add_paragraph(("☑ " if a["done"] else "☐ ") + a["text"], style="List Bullet")
    if d["segments"]:
        doc.add_heading("Transcript", 1)
        for g in grouped(d["segments"]):
            par = doc.add_paragraph()
            r = par.add_run(f"{g['speaker']}  [{ts(g['start'])}]")
            r.bold = True
            par.add_run("\n" + g["text"])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


FORMATS = {"md": ("text/markdown", ".md"), "txt": ("text/plain", ".txt"), "pdf": ("application/pdf", ".pdf"),
           "docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx"),
           "srt": ("application/x-subrip", ".srt"), "vtt": ("text/vtt", ".vtt"), "json": ("application/json", ".json")}


def render_export(d: dict, fmt: str) -> bytes:
    if fmt == "md":
        return to_markdown(d).encode()
    if fmt == "txt":
        return to_text(d).encode()
    if fmt == "pdf":
        return to_pdf(d)
    if fmt == "docx":
        return to_docx(d)
    if fmt in ("srt", "vtt"):
        return to_srt(d, fmt == "vtt").encode()
    if fmt == "json":
        return (d["folder"] / "recording.json").read_bytes()
    raise HTTPException(400, "unknown format")


def safe_name(s: str) -> str:
    return re.sub(r"[^\w\- ]+", "", s).strip().replace(" ", "-")[:80] or "recording"


@router.get("/api/recordings/{rec_id}/export/{fmt}")
async def api_export_one(request: Request, rec_id: str, fmt: str, summary: str = "auto", transcript: int = 1):
    u = require_user(request)
    if fmt == "audio":
        audio = find_audio(Path(entry_or_404(u, rec_id)["_folder"]))
        if not audio:
            raise HTTPException(404, "no audio downloaded")
        return FileResponse(audio, filename=safe_name(entry_or_404(u, rec_id)["title"]) + audio.suffix)
    if fmt not in FORMATS:
        raise HTTPException(400, "Format must be one of: " + ", ".join([*FORMATS, "audio"]))
    d = await asyncio.to_thread(export_doc, u, rec_id, summary, bool(transcript))
    data = await asyncio.to_thread(render_export, d, fmt)
    mime, ext = FORMATS[fmt]
    name = f"{(entry_or_404(u, rec_id).get('recording_at') or '')[:10]}_{safe_name(d['title'])}{ext}"
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})


async def build_zip(uid: int, ids: list[str], formats: list[str], audio: bool, job: dict) -> dict:
    u = get_user(uid)
    out_dir = DATA_DIR / "exports" / u["username"]
    out_dir.mkdir(parents=True, exist_ok=True)
    name = f"pocket-library-{datetime.now():%Y%m%d-%H%M%S}.zip"
    path = out_dir / name

    def work():
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for i, rid in enumerate(ids, 1):
                job["progress"] = f"Exporting {i} of {len(ids)}…"
                e = INDEX.get((uid, rid))
                if not e:
                    continue
                d = export_doc(u, rid)
                base = f"{(e.get('recording_at') or '')[:10]}_{safe_name(e['title'])}_{rid[:6]}"
                for fmt in formats:
                    z.writestr(f"{base}/{base}{FORMATS[fmt][1]}", render_export(d, fmt))
                if audio:
                    a = find_audio(d["folder"])
                    if a:
                        z.write(a, f"{base}/{base}{a.suffix}", compress_type=zipfile.ZIP_STORED)
    await asyncio.to_thread(work)
    return {"file": name, "size": path.stat().st_size, "count": len(ids)}


@router.post("/api/export")
async def api_export_bulk(request: Request):
    u = require_user(request)
    body = await json_body(request)
    ids = body.get("ids")
    if ids == "all" or not ids:
        ids = [rid for (uid, rid) in INDEX if uid == u["id"]]
    ids = [i for i in ids if (u["id"], i) in INDEX]
    formats = [f for f in (body.get("formats") or ["md"]) if f in FORMATS] or ["md"]
    if not ids:
        raise HTTPException(400, "Nothing to export")
    return start_job(u["id"], "export", lambda job: build_zip(u["id"], ids, formats, bool(body.get("audio")), job))


@router.get("/api/exports/{name}")
async def api_export_download(request: Request, name: str):
    u = require_user(request)
    if not re.fullmatch(r"pocket-library-[\d-]+\.zip", name):
        raise HTTPException(404, "not found")
    p = DATA_DIR / "exports" / u["username"] / name
    if not p.exists():
        raise HTTPException(404, "This export has expired. Make a new one.")
    return FileResponse(p, filename=name, media_type="application/zip")
