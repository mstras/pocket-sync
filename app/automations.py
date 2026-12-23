"""Outgoing webhooks, Obsidian / Markdown vault sync, and ICS/CalDAV calendar matching.

- Outgoing webhooks: POST JSON payloads to n8n, Home Assistant, Slack/Discord bridges, or ntfy when
  recordings sync, summaries finish, or Daily Highlights are written. Optional HMAC-SHA256 signing.
- Obsidian / Markdown vault export: write clean YAML-frontmatter Markdown files to a mounted vault
  folder (OBSIDIAN_DIR / VAULT_DIR or Admin Settings) automatically on sync or on demand.
- Calendar matching: fetch read-only .ics feeds (Google Calendar, iCloud, Fastmail, Nextcloud/CalDAV)
  to match recording timestamps to meeting titles and attendee names (fed into speaker hints!).
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, HTTPException, Request

from .main import INDEX, db, entry_or_404, get_user, index_folder, json_body, log, require_user, setting
from .render import named_segments, slug, write_text

router = APIRouter()
WEBHOOK_EVENTS = ("recording.synced", "summary.created", "highlights.created")
_ICS_CACHE: dict[int, tuple[float, list[dict]]] = {}
ICS_TTL = 900.0


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_automation_tables():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS outgoing_webhooks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            url TEXT NOT NULL,
            secret TEXT DEFAULT '',
            events TEXT NOT NULL,
            enabled INTEGER DEFAULT 1,
            created_at TEXT,
            last_status TEXT,
            last_at TEXT
        );
        CREATE TABLE IF NOT EXISTS calendar_feeds (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            url TEXT NOT NULL,
            auto_title INTEGER DEFAULT 1,
            auto_speakers INTEGER DEFAULT 1,
            enabled INTEGER DEFAULT 1,
            created_at TEXT,
            last_synced TEXT,
            last_error TEXT
        );
        """)


def _valid_http_url(url: str) -> bool:
    try:
        u = urlparse(url)
        return u.scheme in ("http", "https") and bool(u.netloc)
    except Exception:
        return False


# ---------------------------------------------------------------- Obsidian / Markdown Vault sync
def vault_dir() -> Path | None:
    raw = (setting("vault_dir") or os.getenv("OBSIDIAN_DIR") or os.getenv("VAULT_DIR") or "").strip()
    return Path(raw) if raw else None


def _yaml_escape(s: str) -> str:
    s = str(s or "").replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{s}"'


def render_vault_markdown(u: dict, rec_id: str) -> tuple[str, str]:
    """Build a clean Obsidian/YAML-frontmatter Markdown document for one recording."""
    from .delivery import best_summary, grouped, public_url
    from .features import action_items, load, ts, user_settings
    from .meta import get_note, is_pinned

    e, folder, rec, segs = load(u, rec_id)
    s = user_settings(u["id"])
    got = best_summary(folder, [s["email_template"], s["auto_template"]])
    summ_name, summ_md = got if got else (None, "")
    items = action_items(folder, rec, uid=u["id"], rec_id=rec_id)
    note = get_note(u["id"], rec_id)
    pinned = is_pinned(u["id"], rec_id)
    when = e.get("recording_at") or ""
    date = when[:10] if len(when) >= 10 else "undated"
    tags = [t["name"] for t in e.get("tags") or [] if t.get("name")]
    speakers = e.get("speakers") or []
    link = f"{public_url()}/#{rec_id}" if public_url() else ""

    fm = [
        "---",
        f"id: {_yaml_escape(rec_id)}",
        f"title: {_yaml_escape(e['title'])}",
        f"date: {_yaml_escape(when)}",
        f"duration_minutes: {round((e.get('duration') or 0) / 60)}",
        f"source: {_yaml_escape(e.get('source') or 'pocket')}",
        f"pinned: {'true' if pinned else 'false'}",
    ]
    if link:
        fm.append(f"url: {_yaml_escape(link)}")
    if speakers:
        fm.append("speakers:")
        fm += [f"  - {_yaml_escape(sp)}" for sp in speakers]
    if tags:
        fm.append("tags:")
        fm += [f"  - {_yaml_escape(t)}" for t in tags]
    fm.append("---")

    parts = ["\n".join(fm), "", f"# {e['title']}", ""]
    if note.strip():
        parts += ["## Notes", "", note.strip(), ""]
    if summ_md.strip():
        parts += [f"## {summ_name or 'Summary'}", "", summ_md.strip(), ""]
    if items:
        parts += ["## Action items", ""]
        for it in items:
            extra = " · ".join(x for x in (it.get("owner"), it.get("due")) if x)
            parts.append(f"- [{'x' if it.get('done') else ' '}] {it['text']}" + (f" ({extra})" if extra else ""))
        parts.append("")
    if segs:
        parts += ["## Transcript", ""]
        for g in grouped(segs):
            parts += [f"**{g['speaker']}** [{ts(g['start'])}]  ", g["text"], ""]
    rel = f"{date[:4]}/{date}_{slug(e['title'])}_{rec_id[:8]}.md"
    return rel, "\n".join(parts).rstrip() + "\n"


def sync_to_vault(uid: int, rec_id: str) -> Path | None:
    root = vault_dir()
    if not root:
        return None
    from .features import user_settings
    if not user_settings(uid).get("vault_sync", False):
        return None
    u = get_user(uid)
    if not u or (uid, rec_id) not in INDEX:
        return None
    rel, md = render_vault_markdown(u, rec_id)
    dest = root / u["username"] / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    write_text(dest, md)
    return dest


@router.post("/api/vault/sync")
async def api_vault_sync(request: Request):
    """Export all of the current user's recordings into the configured Obsidian/Markdown vault folder."""
    u = require_user(request)
    root = vault_dir()
    if not root:
        raise HTTPException(400, "No vault folder is configured. An admin can set OBSIDIAN_DIR in .env or Settings → Server.")
    from .features import start_job

    async def run(job):
        mine = [rid for (uid, rid) in list(INDEX) if uid == u["id"]]
        wrote = 0
        for i, rid in enumerate(mine, 1):
            job["progress"] = f"Writing {i} of {len(mine)} to vault…"
            try:
                rel, md = await asyncio.to_thread(render_vault_markdown, u, rid)
                dest = root / u["username"] / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                await asyncio.to_thread(write_text, dest, md)
                wrote += 1
            except Exception as ex:
                log.warning("[%s] vault write failed for %s: %s", u["username"], rid, ex)
        return {"written": wrote, "folder": str(root / u["username"])}

    return start_job(u["id"], "vault", run)


# ---------------------------------------------------------------- Outgoing webhooks
async def _deliver_webhook(row: dict, event: str, payload: dict) -> tuple[bool, str]:
    body = json.dumps({
        "event": event,
        "timestamp": now_iso(),
        "data": payload,
    }, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "pocket-sync-webhook/1.6",
        "X-PocketLibrary-Event": event,
    }
    if row.get("secret"):
        sig = hmac.new(row["secret"].encode("utf-8"), body, hashlib.sha256).hexdigest()
        headers["X-PocketLibrary-Signature"] = f"sha256={sig}"
    last = "failed"
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(timeout=15) as c:
                r = await c.post(row["url"], content=body, headers=headers)
            if 200 <= r.status_code < 300:
                return True, f"{r.status_code} OK"
            last = f"HTTP {r.status_code}"
            if r.status_code < 500 and r.status_code != 429:
                return False, last
        except Exception as ex:
            last = str(ex)[:120]
        if attempt < 2:
            await asyncio.sleep(2 ** attempt)
    return False, last


async def fire_webhooks(uid: int, event: str, payload: dict):
    with db() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT * FROM outgoing_webhooks WHERE user_id=? AND enabled=1", (uid,)
        ).fetchall()]
    for row in rows:
        try:
            evs = json.loads(row["events"] or "[]")
        except Exception:
            evs = []
        if evs and event not in evs:
            continue
        ok, status = await _deliver_webhook(row, event, payload)
        with db() as c:
            c.execute("UPDATE outgoing_webhooks SET last_status=?, last_at=? WHERE id=?",
                      (status, now_iso(), row["id"]))
        if not ok:
            log.warning("webhook %s (%s) failed: %s", row["name"], event, status)


def _webhook_public(r: dict) -> dict:
    return {
        "id": r["id"],
        "name": r["name"],
        "url": r["url"],
        "secret_set": bool(r["secret"]),
        "events": json.loads(r["events"] or "[]"),
        "enabled": bool(r["enabled"]),
        "created_at": r["created_at"],
        "last_status": r["last_status"],
        "last_at": r["last_at"],
    }


@router.get("/api/webhooks")
async def api_webhooks(request: Request):
    u = require_user(request)
    with db() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT * FROM outgoing_webhooks WHERE user_id=? ORDER BY id DESC", (u["id"],)
        ).fetchall()]
    return {"webhooks": [_webhook_public(r) for r in rows], "events": list(WEBHOOK_EVENTS)}


@router.post("/api/webhooks")
async def api_webhook_create(request: Request):
    u = require_user(request)
    body = await json_body(request)
    name = (body.get("name") or "Webhook").strip()[:60] or "Webhook"
    url = (body.get("url") or "").strip()
    if not _valid_http_url(url):
        raise HTTPException(400, "Enter a valid http:// or https:// webhook URL")
    events = [e for e in (body.get("events") or list(WEBHOOK_EVENTS)) if e in WEBHOOK_EVENTS] or list(WEBHOOK_EVENTS)
    secret = str(body.get("secret") or "").strip()[:200]
    with db() as c:
        cur = c.execute(
            "INSERT INTO outgoing_webhooks (user_id, name, url, secret, events, enabled, created_at) VALUES (?,?,?,?,?,1,?)",
            (u["id"], name, url, secret, json.dumps(events), now_iso()),
        )
        row = dict(c.execute("SELECT * FROM outgoing_webhooks WHERE id=?", (cur.lastrowid,)).fetchone())
    return _webhook_public(row)


@router.put("/api/webhooks/{wid}")
async def api_webhook_update(request: Request, wid: int):
    u = require_user(request)
    body = await json_body(request)
    with db() as c:
        row = c.execute("SELECT * FROM outgoing_webhooks WHERE id=? AND user_id=?", (wid, u["id"])).fetchone()
        if not row:
            raise HTTPException(404, "webhook not found")
        r = dict(row)
        name = (body.get("name") if "name" in body else r["name"]).strip()[:60] or "Webhook"
        url = (body.get("url") if "url" in body else r["url"]).strip()
        if not _valid_http_url(url):
            raise HTTPException(400, "Enter a valid http:// or https:// webhook URL")
        events = ([e for e in body["events"] if e in WEBHOOK_EVENTS] or list(WEBHOOK_EVENTS)) if "events" in body \
            else json.loads(r["events"] or "[]")
        secret = str(body["secret"]).strip()[:200] if body.get("secret") else r["secret"]
        enabled = int(bool(body.get("enabled", r["enabled"])))
        c.execute("UPDATE outgoing_webhooks SET name=?, url=?, secret=?, events=?, enabled=? WHERE id=?",
                  (name, url, secret, json.dumps(events), enabled, wid))
        updated = dict(c.execute("SELECT * FROM outgoing_webhooks WHERE id=?", (wid,)).fetchone())
    return _webhook_public(updated)


@router.delete("/api/webhooks/{wid}")
async def api_webhook_delete(request: Request, wid: int):
    u = require_user(request)
    with db() as c:
        c.execute("DELETE FROM outgoing_webhooks WHERE id=? AND user_id=?", (wid, u["id"]))
    return {"ok": True}


@router.post("/api/webhooks/{wid}/test")
async def api_webhook_test(request: Request, wid: int):
    u = require_user(request)
    with db() as c:
        row = c.execute("SELECT * FROM outgoing_webhooks WHERE id=? AND user_id=?", (wid, u["id"])).fetchone()
    if not row:
        raise HTTPException(404, "webhook not found")
    ok, status = await _deliver_webhook(dict(row), "test", {"message": "Hello from Pocket Library", "user": u["username"]})
    with db() as c:
        c.execute("UPDATE outgoing_webhooks SET last_status=?, last_at=? WHERE id=?", (status, now_iso(), wid))
    if not ok:
        raise HTTPException(502, f"Webhook failed: {status}")
    return {"ok": True, "status": status}


# ---------------------------------------------------------------- ICS / CalDAV calendar matching
def _parse_ics_dt(val: str, params: str, default_tz: ZoneInfo) -> datetime | None:
    val = val.strip()
    tz = default_tz
    m_tz = re.search(r"TZID=([^;:]+)", params, re.I)
    if m_tz:
        try:
            tz = ZoneInfo(m_tz.group(1).strip('"'))
        except Exception:
            pass
    try:
        if val.endswith("Z"):
            return datetime.strptime(val, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        if "T" in val:
            return datetime.strptime(val[:15], "%Y%m%dT%H%M%S").replace(tzinfo=tz).astimezone(timezone.utc)
        if len(val) == 8 and val.isdigit():
            return datetime.strptime(val, "%Y%m%d").replace(tzinfo=tz).astimezone(timezone.utc)
    except Exception:
        return None
    return None


def parse_ics(text: str, default_tz_name: str = "UTC") -> list[dict]:
    """Pure-Python RFC 5545 VEVENT parser for title, start/end timestamps, and attendee names."""
    try:
        default_tz = ZoneInfo(default_tz_name)
    except Exception:
        default_tz = timezone.utc
    # Unfold RFC 5545 folded lines (CRLF/LF followed by space or tab)
    unfolded = re.sub(r"\r?\n[ \t]", "", text or "")
    events: list[dict] = []
    cur: dict | None = None
    for line in unfolded.splitlines():
        line = line.strip()
        if line == "BEGIN:VEVENT":
            cur = {"summary": "", "start": None, "end": None, "attendees": []}
            continue
        if line == "END:VEVENT":
            if cur and cur["start"] and cur["summary"]:
                if not cur["end"]:
                    cur["end"] = cur["start"] + timedelta(hours=1)
                events.append(cur)
            cur = None
            continue
        if cur is None or ":" not in line:
            continue
        head, _, val = line.partition(":")
        prop, _, params = head.partition(";")
        prop = prop.upper()
        if prop == "SUMMARY":
            cur["summary"] = val.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").strip()
        elif prop == "DTSTART":
            cur["start"] = _parse_ics_dt(val, params, default_tz)
        elif prop == "DTEND":
            cur["end"] = _parse_ics_dt(val, params, default_tz)
        elif prop in ("ATTENDEE", "ORGANIZER"):
            m_cn = re.search(r"CN=([^;:]+)", params, re.I)
            name = m_cn.group(1).strip('"').strip() if m_cn else ""
            if not name and val.lower().startswith("mailto:"):
                local_part = val[7:].split("@", 1)[0]
                if "." in local_part:
                    name = " ".join(p.capitalize() for p in re.split(r"[._-]+", local_part) if p)
            if name and "@" not in name and name not in cur["attendees"]:
                cur["attendees"].append(name[:60])
    return events


async def _fetch_feed(feed: dict, tz_name: str) -> list[dict]:
    cached = _ICS_CACHE.get(feed["id"])
    if cached and time.time() - cached[0] < ICS_TTL:
        return cached[1]
    try:
        async with httpx.AsyncClient(timeout=20, follow_redirects=True) as c:
            r = await c.get(feed["url"], headers={"User-Agent": "pocket-sync/1.6"})
            r.raise_for_status()
        evs = parse_ics(r.text, tz_name)
        _ICS_CACHE[feed["id"]] = (time.time(), evs)
        with db() as c:
            c.execute("UPDATE calendar_feeds SET last_synced=?, last_error='' WHERE id=?", (now_iso(), feed["id"]))
        return evs
    except Exception as ex:
        with db() as c:
            c.execute("UPDATE calendar_feeds SET last_error=? WHERE id=?", (str(ex)[:200], feed["id"]))
        return cached[1] if cached else []


def calendar_hints(folder: Path) -> str:
    """Return matched calendar event title & attendees as extra context for speaker identification."""
    p = folder / "calendar.json"
    if not p.exists():
        return ""
    try:
        cal = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return ""
    att = cal.get("attendees") or []
    title = cal.get("summary") or ""
    if not title and not att:
        return ""
    out = f"Calendar event matching this recording: {title}." if title else ""
    if att:
        out += (" " if out else "") + "Invited attendees: " + ", ".join(att[:20]) + "."
    return out


async def match_calendar_for_recording(uid: int, rec_id: str, apply_title: bool = True) -> dict | None:
    """Find a calendar event overlapping this recording's timestamp (±15 min)."""
    with db() as c:
        feeds = [dict(r) for r in c.execute(
            "SELECT * FROM calendar_feeds WHERE user_id=? AND enabled=1", (uid,)
        ).fetchall()]
    if not feeds:
        return None
    e = INDEX.get((uid, rec_id))
    if not e or not e.get("recording_at"):
        return None
    try:
        rec_dt = datetime.fromisoformat(e["recording_at"].replace("Z", "+00:00"))
        if rec_dt.tzinfo is None:
            rec_dt = rec_dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None
    from .features import user_settings
    tz_name = user_settings(uid).get("timezone") or "UTC"
    best = None
    best_dist = timedelta(minutes=16)
    best_feed = None
    for feed in feeds:
        evs = await _fetch_feed(feed, tz_name)
        for ev in evs:
            s_dt, e_dt = ev["start"], ev["end"]
            # Match if recording started within [start - 15m, end]
            if s_dt - timedelta(minutes=15) <= rec_dt <= e_dt:
                dist = abs(rec_dt - s_dt)
                if dist < best_dist:
                    best_dist = dist
                    best = ev
                    best_feed = feed
    if not best:
        return None
    folder = Path(e["_folder"])
    matched = {
        "summary": best["summary"],
        "start": best["start"].isoformat(),
        "end": best["end"].isoformat(),
        "attendees": best["attendees"],
        "feed": best_feed["name"],
    }
    write_text(folder / "calendar.json", json.dumps(matched, indent=2, ensure_ascii=False))
    if apply_title and best_feed.get("auto_title") and not e.get("renamed"):
        from .uploads import generic_name
        orig = e.get("original_title") or ""
        if not orig or orig.lower() == "untitled" or generic_name(orig):
            with db() as c:
                c.execute(
                    "INSERT OR IGNORE INTO custom_titles (user_id, rec_id, title, updated_at) VALUES (?,?,?,?)",
                    (uid, rec_id, best["summary"][:200], now_iso()),
                )
            index_folder(uid, folder)
    return matched


@router.get("/api/calendars")
async def api_calendars(request: Request):
    u = require_user(request)
    with db() as c:
        rows = [dict(r) for r in c.execute(
            "SELECT id, name, url, auto_title, auto_speakers, enabled, created_at, last_synced, last_error "
            "FROM calendar_feeds WHERE user_id=? ORDER BY id DESC", (u["id"],)
        ).fetchall()]
    for r in rows:
        # Mask secret query tokens in calendar URLs when displaying
        u_parsed = urlparse(r["url"])
        r["url_hint"] = f"{u_parsed.scheme}://{u_parsed.netloc}/…/{Path(u_parsed.path).name[:24]}"
        r["auto_title"] = bool(r["auto_title"])
        r["auto_speakers"] = bool(r["auto_speakers"])
        r["enabled"] = bool(r["enabled"])
    return {"calendars": rows}


@router.post("/api/calendars")
async def api_calendar_add(request: Request):
    u = require_user(request)
    body = await json_body(request)
    name = (body.get("name") or "Calendar").strip()[:60] or "Calendar"
    url = (body.get("url") or "").strip()
    if url.startswith("webcal://"):
        url = "https://" + url[9:]
    if not _valid_http_url(url):
        raise HTTPException(400, "Enter a valid https:// (or webcal://) .ics calendar URL")
    auto_title = int(bool(body.get("auto_title", True)))
    auto_speakers = int(bool(body.get("auto_speakers", True)))
    # Verify the feed is reachable & valid ICS right away
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=True) as c:
            r = await c.get(url, headers={"User-Agent": "pocket-sync/1.6"})
            r.raise_for_status()
        if "BEGIN:VCALENDAR" not in r.text:
            raise HTTPException(400, "That URL didn't return an iCalendar (.ics) feed")
        evs = parse_ics(r.text)
    except HTTPException:
        raise
    except Exception as ex:
        raise HTTPException(400, f"Couldn't fetch calendar feed: {ex}")
    with db() as c:
        cur = c.execute(
            "INSERT INTO calendar_feeds (user_id, name, url, auto_title, auto_speakers, enabled, created_at, last_synced, last_error) "
            "VALUES (?,?,?,?,?,1,?,?, '')",
            (u["id"], name, url, auto_title, auto_speakers, now_iso(), now_iso()),
        )
        cid = cur.lastrowid
    _ICS_CACHE[cid] = (time.time(), evs)
    return {"ok": True, "id": cid, "events_found": len(evs)}


@router.delete("/api/calendars/{cid}")
async def api_calendar_delete(request: Request, cid: int):
    u = require_user(request)
    with db() as c:
        c.execute("DELETE FROM calendar_feeds WHERE id=? AND user_id=?", (cid, u["id"]))
    _ICS_CACHE.pop(cid, None)
    return {"ok": True}


@router.post("/api/recordings/{rec_id}/calendar-match")
async def api_calendar_match(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    matched = await match_calendar_for_recording(u["id"], rec_id, apply_title=True)
    if not matched:
        return {"ok": True, "matched": None, "message": "No overlapping calendar event found."}
    return {"ok": True, "matched": matched}
