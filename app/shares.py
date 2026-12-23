"""Share links: a read-only web page for one recording that anyone with the link can open, no sign-in.

The owner picks what the page shows (summary, action items, transcript, audio) and how long the link works,
and can turn it off at any time. Pages show the recording as it is now, so renamed speakers or a newer
summary appear on the page too. Links stop working while the recording is in Trash and are removed when
it's deleted for good.
"""
from __future__ import annotations

import json
import re
import secrets
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse

from .main import INDEX, db, entry_or_404, find_audio, json_body, log, require_user
from .render import named_segments

router = APIRouter()
PARTS = ("summary", "actions", "transcript", "audio")
EXPIRY = {"1": 1, "7": 7, "30": 30, "never": None}


def init_share_tables():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS shares (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, rec_id TEXT, token TEXT UNIQUE,
            parts TEXT, summary_key TEXT, created_at TEXT, expires_at TEXT, views INTEGER DEFAULT 0,
            last_viewed TEXT, revoked INTEGER DEFAULT 0)""")


def now() -> datetime:
    return datetime.now(timezone.utc)


def share_url(request: Request, token: str) -> str:
    from .delivery import public_url
    return f"{public_url() or str(request.base_url).rstrip('/')}/s/{token}"


def forget_shares(uid: int, rec_id: str):
    """Called when a recording is deleted for good."""
    with db() as c:
        c.execute("DELETE FROM shares WHERE user_id=? AND rec_id=?", (uid, rec_id))


def live(row) -> bool:
    return not row["revoked"] and (not row["expires_at"] or row["expires_at"] > now().isoformat())


def row_out(request: Request, r) -> dict:
    e = INDEX.get((r["user_id"], r["rec_id"]))
    return {"id": r["id"], "rec_id": r["rec_id"], "title": e["title"] if e else "(in Trash)", "url": share_url(request, r["token"]),
            "parts": json.loads(r["parts"]), "summary_key": r["summary_key"], "created_at": r["created_at"],
            "expires_at": r["expires_at"], "views": r["views"], "last_viewed": r["last_viewed"],
            "active": live(r) and bool(e), "expired": bool(r["expires_at"] and r["expires_at"] <= now().isoformat())}

# ---------------------------------------------------------------- what can be shared
def summaries_for(folder: Path) -> list[dict]:
    out = []
    if (folder / "summary.md").exists():
        out.append({"key": "pocket", "name": "Pocket summary"})
    try:
        meta = json.loads((folder / "summaries" / "index.json").read_text(encoding="utf-8"))
    except Exception:
        meta = {}
    for tid, m in sorted(meta.items(), key=lambda kv: kv[1].get("created_at") or "", reverse=True):
        if (folder / "summaries" / f"{tid}.md").exists():
            out.append({"key": tid, "name": m.get("name") or tid})
    return out


def strip_actions(md: str) -> str:
    """Pocket's summary repeats the action items; the page has its own section for them."""
    return re.sub(r"(?ims)^#{1,3}\s*action items\s*$.*?(?=^#{1,3}\s|\Z)", "", md).strip()


def summary_md(folder: Path, key: str | None, strip: bool) -> tuple[str, str]:
    options = summaries_for(folder)
    pick = next((o for o in options if o["key"] == key), options[0] if options else None)
    if not pick:
        return "", ""
    p = folder / "summary.md" if pick["key"] == "pocket" else folder / "summaries" / f"{pick['key']}.md"
    md = p.read_text(encoding="utf-8")
    return (strip_actions(md) if strip else md), pick["name"]

# ---------------------------------------------------------------- owner endpoints
@router.get("/api/recordings/{rec_id}/shares")
async def api_shares_for(request: Request, rec_id: str):
    u = require_user(request)
    e = entry_or_404(u, rec_id)
    folder = Path(e["_folder"])
    with db() as c:
        rows = c.execute("SELECT * FROM shares WHERE user_id=? AND rec_id=? AND revoked=0 ORDER BY id DESC",
                         (u["id"], rec_id)).fetchall()
    from .delivery import public_url
    return {"links": [row_out(request, r) for r in rows], "summaries": summaries_for(folder),
            "has_audio": bool(find_audio(folder)), "has_transcript": bool(named_segments(
                json.loads((folder / "recording.json").read_text(encoding="utf-8")), folder)),
            "public_url_set": bool(public_url())}


@router.post("/api/recordings/{rec_id}/shares")
async def api_share_create(request: Request, rec_id: str):
    u = require_user(request)
    e = entry_or_404(u, rec_id)
    body = await json_body(request)
    parts = [p for p in (body.get("parts") or []) if p in PARTS]
    if not parts:
        raise HTTPException(400, "Choose at least one thing to share.")
    exp = str(body.get("expires", "7"))
    if exp not in EXPIRY:
        raise HTTPException(400, "expires must be 1, 7, 30 or never")
    days = EXPIRY[exp]
    token = secrets.token_urlsafe(18)
    with db() as c:
        cur = c.execute("INSERT INTO shares (user_id, rec_id, token, parts, summary_key, created_at, expires_at) "
                        "VALUES (?,?,?,?,?,?,?)",
                        (u["id"], rec_id, token, json.dumps(parts), body.get("summary_key") or None, now().isoformat(),
                         (now() + timedelta(days=days)).isoformat() if days else None))
        row = c.execute("SELECT * FROM shares WHERE id=?", (cur.lastrowid,)).fetchone()
    log.info("[%s] shared %s (%s, %s)", u["username"], rec_id, "+".join(parts), f"{days} days" if days else "no expiry")
    return row_out(request, row)


@router.get("/api/shares")
async def api_shares_all(request: Request):
    u = require_user(request)
    with db() as c:
        rows = c.execute("SELECT * FROM shares WHERE user_id=? AND revoked=0 ORDER BY id DESC", (u["id"],)).fetchall()
    return {"links": [row_out(request, r) for r in rows]}


@router.delete("/api/shares/{sid}")
async def api_share_revoke(request: Request, sid: int):
    u = require_user(request)
    with db() as c:
        n = c.execute("UPDATE shares SET revoked=1 WHERE id=? AND user_id=?", (sid, u["id"])).rowcount
    if not n:
        raise HTTPException(404, "link not found")
    return {"ok": True}

# ---------------------------------------------------------------- the public page
def _share(token: str):
    with db() as c:
        r = c.execute("SELECT * FROM shares WHERE token=?", (token,)).fetchone()
    if not r or not live(r):
        return None, None
    e = INDEX.get((r["user_id"], r["rec_id"]))
    return (r, e) if e else (None, None)


def _gone() -> HTMLResponse:
    return HTMLResponse(PAGE.format(title="Link not available", head="", body="""<main class="gone">
      <h1>This link isn't available</h1><p>It may have expired, or the person who shared it turned it off.</p></main>"""),
        status_code=404, headers=NOINDEX)


NOINDEX = {"X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "no-referrer", "Cache-Control": "private, no-store"}


def fmt_ts(s: float) -> str:
    s = int(s or 0)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def fmt_dur(s: float) -> str:
    m = round((s or 0) / 60)
    return f"{m // 60} h {m % 60} min" if m >= 60 else f"{max(m, 1)} min"


@router.get("/s/{token}", response_class=HTMLResponse)
async def share_page(token: str):
    from .delivery import md_to_html
    from .features import action_items
    r, e = _share(token)
    if not r:
        return _gone()
    with db() as c:
        c.execute("UPDATE shares SET views=views+1, last_viewed=? WHERE id=?", (now().isoformat(), r["id"]))
    folder = Path(e["_folder"])
    rec = json.loads((folder / "recording.json").read_text(encoding="utf-8"))
    parts = json.loads(r["parts"])
    when = ""
    try:
        when = datetime.fromisoformat(e["recording_at"].replace("Z", "+00:00")).strftime("%A, %B %-d, %Y")
    except Exception:
        pass
    segs = named_segments(rec, folder) if ("transcript" in parts) else []
    speakers = sorted({s.get("speaker") or "" for s in (segs or named_segments(rec, folder))} - {""})
    sections, nav = [], []
    if "audio" in parts and find_audio(folder):
        sections.append(f'<audio id="player" controls preload="metadata" src="/s/{token}/audio"></audio>')
    if "summary" in parts:
        md, name = summary_md(folder, r["summary_key"], strip="actions" in parts)
        first = md.lstrip().split("\n", 1)
        if first and first[0].startswith("#") and e["title"].lower()[:20] in first[0].lower():
            md = first[1] if len(first) > 1 else ""  # drop a heading that just repeats the title
        if md.strip():
            nav.append('<a href="#summary">Summary</a>')
            sections.append(f'<section id="summary"><h2>Summary <small>{escape(name)}</small></h2>'
                            f'<div class="md">{md_to_html(md)}</div></section>')
    if "actions" in parts:
        items = action_items(folder, rec, uid=r["user_id"], rec_id=r["rec_id"])
        if items:
            nav.append('<a href="#actions">Action items</a>')
            lis = "".join(f'<li class="{"done" if i.get("done") else ""}"><span class="box"></span><span>{escape(i["text"])}'
                          + (f' <em>{escape(i["owner"])}</em>' if i.get("owner") else "")
                          + (f' <em>· {escape(i["due"])}</em>' if i.get("due") else "") + "</span></li>" for i in items)
            sections.append(f'<section id="actions"><h2>Action items</h2><ul class="actions">{lis}</ul></section>')
    if "transcript" in parts and segs:
        nav.append('<a href="#transcript">Transcript</a>')
        audio_on = "audio" in parts
        rows = "".join(
            f'<div class="seg"><div class="who"><b>{escape(s.get("speaker") or "")}</b>'
            + (f'<button class="ts" data-t="{float(s.get("start") or 0):.1f}">{fmt_ts(s.get("start"))}</button>' if audio_on
               else f'<span class="ts">{fmt_ts(s.get("start"))}</span>')
            + f'</div><p>{escape(s.get("text") or "")}</p></div>' for s in segs)
        sections.append(f'<section id="transcript"><h2>Transcript</h2>{rows}</section>')
    if not nav and not sections:
        sections.append('<p class="muted">Nothing to show yet.</p>')
    meta = " · ".join(x for x in [escape(when), escape(fmt_dur(e.get("duration") or 0)),
                                  escape(", ".join(speakers)) if speakers else ""] if x)
    expiry = ""
    if r["expires_at"]:
        expiry = "This link works until " + datetime.fromisoformat(r["expires_at"]).strftime("%B %-d, %Y") + "."
    body = f"""<header><div class="brand"><span class="dot"></span>Pocket Library</div></header>
    <main><h1>{escape(e['title'])}</h1><div class="meta">{meta}</div>
      {f'<nav>{"".join(nav)}</nav>' if len(nav) > 1 else ""}
      {"".join(sections)}
      <footer>Shared from a private Pocket Library. {expiry}</footer></main>
    <script>
      const p = document.getElementById("player");
      document.querySelectorAll("button.ts").forEach(b => b.onclick = () => {{ if (!p) return; p.currentTime = +b.dataset.t; p.play(); }});
    </script>"""
    head = f'<meta property="og:title" content="{escape(e["title"])}"><meta property="og:description" content="{escape(when)}">'
    return HTMLResponse(PAGE.format(title=escape(e["title"]), head=head, body=body), headers=NOINDEX)


@router.get("/s/{token}/audio")
async def share_audio(token: str):
    r, e = _share(token)
    if not r or "audio" not in json.loads(r["parts"]):
        raise HTTPException(404, "not found")
    audio = find_audio(Path(e["_folder"]))
    if not audio:
        raise HTTPException(404, "no audio")
    import mimetypes
    return FileResponse(audio, media_type=mimetypes.guess_type(audio.name)[0] or "audio/mp4", headers=NOINDEX)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<meta name="referrer" content="no-referrer"><meta name="color-scheme" content="light dark"><title>{title}</title>{head}
<style>
:root{{--bg:#f4f1ea;--panel:#fbf9f4;--ink:#1f1b16;--ink2:#5b544a;--ink3:#8a8276;--line:#e2dccf;--accent:#c2410c;
  --serif:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;--sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,system-ui,sans-serif;--mono:ui-monospace,SFMono-Regular,Menlo,monospace}}
@media (prefers-color-scheme:dark){{:root{{--bg:#171512;--panel:#1f1c18;--ink:#eee8dd;--ink2:#bdb5a8;--ink3:#8d8577;--line:#332f29;--accent:#f0773f}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 var(--sans);-webkit-text-size-adjust:100%}}
header{{max-width:760px;margin:0 auto;padding:18px 20px 0}}
.brand{{display:flex;align-items:center;gap:8px;font:600 13px var(--sans);color:var(--ink3);letter-spacing:.02em}}
.dot{{width:10px;height:10px;border-radius:50%;background:var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 25%,transparent)}}
main{{max-width:760px;margin:0 auto;padding:10px 20px 60px}}
h1{{font:500 clamp(26px,5vw,36px)/1.15 var(--serif);margin:14px 0 8px}}
.meta{{color:var(--ink3);font-size:14px}}
nav{{position:sticky;top:0;z-index:2;display:flex;gap:6px;margin:18px -4px 0;padding:10px 4px;background:var(--bg);border-bottom:1px solid var(--line)}}
nav a{{color:var(--ink2);text-decoration:none;font-size:14px;padding:5px 12px;border:1px solid var(--line);border-radius:999px;background:var(--panel)}}
audio{{width:100%;margin:20px 0 0}}
section{{margin-top:26px;background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:6px 22px 18px;scroll-margin-top:64px}}
h2{{font:600 12px var(--mono);letter-spacing:.09em;text-transform:uppercase;color:var(--ink3);margin:16px 0 8px}}
h2 small{{font:inherit;text-transform:none;letter-spacing:0;color:var(--ink3);opacity:.8;margin-left:6px}}
.md h1,.md h2,.md h3{{font:600 17px/1.3 var(--sans);color:var(--ink);text-transform:none;letter-spacing:0;margin:18px 0 6px}}
.md p,.md li{{color:var(--ink)}}.md ul{{padding-left:20px}}
.actions{{list-style:none;padding:0;margin:0}}
.actions li{{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px solid var(--line)}}
.actions li:last-child{{border:0}}
.box{{flex:none;width:16px;height:16px;margin-top:4px;border:1.5px solid var(--ink3);border-radius:4px}}
.actions li.done span:last-child{{text-decoration:line-through;color:var(--ink3)}}
.actions em{{color:var(--ink3);font-style:normal;font-size:14px}}
.seg{{padding:10px 0;border-bottom:1px solid var(--line)}}.seg:last-child{{border:0}}
.who{{display:flex;gap:10px;align-items:baseline;font-size:14px}}
.ts{{font:12.5px var(--mono);color:var(--ink3);background:none;border:0;padding:0}}
button.ts{{color:var(--accent);cursor:pointer}}
.seg p{{margin:2px 0 0}}
footer{{margin-top:34px;color:var(--ink3);font-size:13px;text-align:center}}
.gone{{text-align:center;padding-top:18vh}}.gone p{{color:var(--ink2)}}.muted{{color:var(--ink3)}}
</style></head><body>{body}</body></html>"""
