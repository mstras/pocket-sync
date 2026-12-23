"""Claude connector: a read-only MCP server at /mcp so Claude (or any MCP client) can search
a user's Pocket Library. Each user creates personal access tokens in Settings; a token only
ever sees its owner's recordings.

Transport: MCP Streamable HTTP, stateless, JSON responses (official `mcp` SDK).
Auth: `Authorization: Bearer psk_…` (or `X-API-Key: psk_…`) on every request.
"""
from __future__ import annotations

import hashlib
import json
import re
import secrets
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Request
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from . import __version__
from .features import action_items, load, search_chunks, summaries_meta, transcript_text, ts, user_settings
from .main import INDEX, db, get_user, json_body, log, require_user

router = APIRouter()
READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False)

# ---------------------------------------------------------------- tokens
def init_connector_tables():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS api_tokens (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            name TEXT, token_hash TEXT UNIQUE, hint TEXT, created_at TEXT, last_used TEXT)""")
        cols = [r[1] for r in c.execute("PRAGMA table_info(api_tokens)")]
        if "scope" not in cols:  # v1.5: "connector" (read-only MCP) or "upload" (share sheet)
            c.execute("ALTER TABLE api_tokens ADD COLUMN scope TEXT DEFAULT 'connector'")


def _hash(tok: str) -> str:
    return hashlib.sha256(tok.encode()).hexdigest()


# The shared "Send to Pocket Library" Shortcut (an iCloud link; it asks for the person's Shortcut URL when added).
# IOS_SHORTCUT_URL in .env overrides it.
IOS_SHORTCUT_URL = "https://www.icloud.com/shortcuts/a5d4d41806b94f86ab544872dd48f1e6"


def token_user(token: str | None, scope: str = "connector") -> dict | None:
    if not token or not token.startswith("psk_"):
        return None
    with db() as c:
        row = c.execute("SELECT id, user_id, expires_at FROM api_tokens WHERE token_hash=? AND COALESCE(scope,'connector')=?",
                        (_hash(token), scope)).fetchone()
        if not row or (row["expires_at"] and row["expires_at"] < datetime.now(timezone.utc).isoformat()):
            return None
        c.execute("UPDATE api_tokens SET last_used=? WHERE id=?", (datetime.now(timezone.utc).isoformat(), row["id"]))
    return get_user(row["user_id"])


def bearer(headers) -> str | None:
    if not headers:
        return None
    auth = headers.get("authorization") or headers.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return (headers.get("x-api-key") or headers.get("X-API-Key") or "").strip() or None


def mcp_url(request: Request) -> str:
    from .delivery import public_url
    root = public_url() or str(request.base_url).rstrip("/")
    proto = request.headers.get("x-forwarded-proto")
    if proto and not public_url():
        root = re.sub(r"^https?", proto, root)
    return f"{root}/mcp"


@router.get("/api/tokens")
async def api_tokens(request: Request):
    u = require_user(request)
    with db() as c:
        rows = c.execute("SELECT id, name, hint, created_at, last_used, COALESCE(scope,'connector') AS scope "
                         "FROM api_tokens WHERE user_id=? ORDER BY id DESC",
                         (u["id"],)).fetchall()
    root = mcp_url(request)[:-4]
    import os
    return {"tokens": [dict(r) for r in rows], "mcp_url": mcp_url(request), "upload_url": f"{root}/api/upload",
            "server_url": root, "ios_shortcut_url": os.getenv("IOS_SHORTCUT_URL", "").strip() or IOS_SHORTCUT_URL}


@router.post("/api/tokens")
async def api_token_create(request: Request):
    u = require_user(request)
    body = await json_body(request)
    scope = "upload" if body.get("scope") == "upload" else "connector"
    default = "iPhone" if scope == "upload" else "Claude"
    name = (body.get("name") or default).strip()[:60] or default
    tok = "psk_" + secrets.token_urlsafe(32)
    with db() as c:
        c.execute("INSERT INTO api_tokens (user_id, name, token_hash, hint, created_at, scope) VALUES (?,?,?,?,?,?)",
                  (u["id"], name, _hash(tok), tok[-4:], datetime.now(timezone.utc).isoformat(), scope))
    log.info("[%s] created %s token %r", u["username"], scope, name)
    return {"token": tok, "name": name, "scope": scope, "mcp_url": mcp_url(request),
            "upload_url": mcp_url(request)[:-4] + "/api/upload",
            "upload_url_with_token": mcp_url(request)[:-4] + "/api/upload?token=" + tok}


@router.delete("/api/tokens/{tid}")
async def api_token_delete(request: Request, tid: int):
    u = require_user(request)
    with db() as c:
        c.execute("DELETE FROM api_tokens WHERE id=? AND user_id=?", (tid, u["id"]))
    from .oauth import forget_token
    forget_token(tid)  # a connected Claude app can't renew it either
    return {"ok": True}

# ---------------------------------------------------------------- MCP server
INSTRUCTIONS = (
    "Pocket Library holds the user's own recordings from their Pocket AI recorder and uploads (meetings, calls, voice memos), "
    "with transcripts, summaries, action items, private notes, people and daily highlights. Use search_recordings to find what was said "
    "about a topic, person or company; list_recordings to browse by date, tag or speaker; get_recording for one "
    "recording's summary, action items, notes and transcript; get_transcript to page through a long transcript; "
    "list_people and get_person_history for contact context and meeting prep. "
    "Cite recordings by title and date, and include the [m:ss] timestamp and link when quoting. "
    "Dates are YYYY-MM-DD in the user's time zone."
)

server = MCPServer(name="pocket-library", title="Pocket Library", version=__version__, instructions=INSTRUCTIONS,
                   website_url="https://github.com/mstras/pocket-sync")


def who(ctx: Context) -> dict:
    u = token_user(bearer(ctx.headers))
    if not u:
        raise ToolError("Not authorised: create an access token in Pocket Library → Settings → Claude connector")
    return u


def link(rec_id: str) -> str | None:
    from .delivery import public_url
    return f"{public_url()}/#{rec_id}" if public_url() else None


def local(iso: str, tz: ZoneInfo, fmt="%Y-%m-%d %H:%M") -> str:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(tz).strftime(fmt)
    except Exception:
        return (iso or "")[:16]


def entries(u: dict, date_from: str = "", date_to: str = "", tag: str = "", speaker: str = "") -> list[dict]:
    tz = ZoneInfo(user_settings(u["id"])["timezone"])
    out = []
    for (uid, _), e in INDEX.items():
        if uid != u["id"]:
            continue
        day = local(e.get("recording_at") or "", tz, "%Y-%m-%d")
        if (date_from and day < date_from) or (date_to and day > date_to):
            continue
        if tag and tag.lower() not in {(t["name"] or "").lower() for t in e["tags"]}:
            continue
        if speaker and not any(speaker.lower() in s.lower() for s in e["speakers"]):
            continue
        out.append(e)
    return sorted(out, key=lambda e: e.get("recording_at") or "", reverse=True)


def meta(e: dict, tz: ZoneInfo) -> dict:
    return {"id": e["id"], "title": e["title"], "when": local(e.get("recording_at") or "", tz),
            "minutes": round((e.get("duration") or 0) / 60), "speakers": e["speakers"],
            "tags": [t["name"] for t in e["tags"]], "link": link(e["id"])}


def check_date(v: str, name: str):
    if v and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        raise ToolError(f"{name} must be YYYY-MM-DD")


@server.tool(title="Search recordings", annotations=READ)
def search_recordings(query: str, ctx: Context, date_from: str = "", date_to: str = "", tag: str = "",
                      speaker: str = "", limit: int = 10) -> str:
    """Full-text search across the user's recordings: transcripts, summaries, titles, speakers and tags.
    Returns the best-matching passages with recording title, date, timestamp and link.
    Optional filters: date_from/date_to (YYYY-MM-DD), tag, speaker (name). limit: 1-25 passages."""
    u = who(ctx)
    check_date(date_from, "date_from"), check_date(date_to, "date_to")
    tz = ZoneInfo(user_settings(u["id"])["timezone"])
    allowed = {e["id"] for e in entries(u, date_from, date_to, tag, speaker)}
    hits = [h for h in search_chunks(u["id"], query, 80) if h["rec_id"] in allowed][:max(1, min(limit, 25))]
    if not hits:
        return json.dumps({"query": query, "results": [], "note": "No matching passages. Try other words, or list_recordings."})
    results = []
    for h in hits:
        e = INDEX.get((u["id"], h["rec_id"]))
        results.append({"recording_id": h["rec_id"], "title": h["title"],
                        "when": local(e.get("recording_at") or "", tz) if e else h["date"],
                        "at": ts(h["start"]) if h.get("start") is not None else "summary",
                        "passage": h["text"][:1200], "link": link(h["rec_id"])})
    return json.dumps({"query": query, "results": results}, ensure_ascii=False)


@server.tool(title="List recordings", annotations=READ)
def list_recordings(ctx: Context, date_from: str = "", date_to: str = "", tag: str = "", speaker: str = "",
                    limit: int = 25, offset: int = 0) -> str:
    """List the user's recordings, newest first, with title, date/time, length, speakers, tags and a one-line preview.
    Filters: date_from/date_to (YYYY-MM-DD, inclusive), tag, speaker. Page with limit (max 100) and offset."""
    u = who(ctx)
    check_date(date_from, "date_from"), check_date(date_to, "date_to")
    tz = ZoneInfo(user_settings(u["id"])["timezone"])
    es = entries(u, date_from, date_to, tag, speaker)
    page = es[max(0, offset):max(0, offset) + max(1, min(limit, 100))]
    return json.dumps({"total": len(es), "offset": offset,
                       "recordings": [{**meta(e, tz), "preview": (e.get("preview") or "")[:200]} for e in page]},
                      ensure_ascii=False)


@server.tool(title="Get a recording", annotations=READ)
def get_recording(recording_id: str, ctx: Context, include_transcript: bool = True, max_transcript_chars: int = 40000) -> str:
    """One recording in full: metadata, Pocket's summary, any template summaries, action items, and the transcript
    with [m:ss] timestamps and speaker names. Long transcripts are cut at max_transcript_chars; use get_transcript
    with an offset to read the rest."""
    u = who(ctx)
    try:
        e, folder, rec, segs = load(u, recording_id)
    except Exception:
        raise ToolError(f"No recording with id {recording_id!r}. Use search_recordings or list_recordings to find ids.")
    tz = ZoneInfo(user_settings(u["id"])["timezone"])
    summ = (folder / "summary.md").read_text(encoding="utf-8") if (folder / "summary.md").exists() else ""
    extra = {m["name"]: (folder / "summaries" / f"{tid}.md").read_text(encoding="utf-8")
             for tid, m in summaries_meta(folder).items() if (folder / "summaries" / f"{tid}.md").exists()}
    text = transcript_text(segs) if include_transcript else ""
    limit = max(2000, min(max_transcript_chars, 200000))
    from .meta import get_note, is_pinned
    return json.dumps({**meta(e, tz), "pinned": is_pinned(u["id"], recording_id),
                       "note": get_note(u["id"], recording_id),
                       "pocket_summary": summ, "other_summaries": extra,
                       "action_items": [{"text": i["text"], "done": i["done"], "owner": i.get("owner") or "", "due": i.get("due") or ""}
                                        for i in action_items(folder, rec, uid=u["id"], rec_id=recording_id)],
                       "transcript": text[:limit], "transcript_chars": len(text),
                       "transcript_truncated": len(text) > limit}, ensure_ascii=False)


@server.tool(title="Read a transcript", annotations=READ)
def get_transcript(recording_id: str, ctx: Context, offset: int = 0, max_chars: int = 40000) -> str:
    """Page through a recording's transcript (speaker names and [m:ss] timestamps). Start at offset 0 and pass
    next_offset to continue."""
    u = who(ctx)
    try:
        e, folder, rec, segs = load(u, recording_id)
    except Exception:
        raise ToolError(f"No recording with id {recording_id!r}.")
    text = transcript_text(segs)
    limit = max(2000, min(max_chars, 200000))
    part = text[max(0, offset):max(0, offset) + limit]
    nxt = offset + len(part)
    return json.dumps({"id": e["id"], "title": e["title"], "offset": offset, "text": part, "total_chars": len(text),
                       "next_offset": nxt if nxt < len(text) else None}, ensure_ascii=False)


@server.tool(title="Action items", annotations=READ)
def get_action_items(ctx: Context, date_from: str = "", date_to: str = "", open_only: bool = True,
                     speaker: str = "", limit: int = 100) -> str:
    """Action items across recordings (from Pocket and AI extraction), newest recordings first.
    Filters: date_from/date_to (YYYY-MM-DD), speaker; open_only skips items marked done."""
    u = who(ctx)
    check_date(date_from, "date_from"), check_date(date_to, "date_to")
    tz = ZoneInfo(user_settings(u["id"])["timezone"])
    out = []
    for e in entries(u, date_from, date_to, "", speaker):
        _, folder, rec, _ = load(u, e["id"])
        for i in action_items(folder, rec, uid=u["id"], rec_id=e["id"]):
            if open_only and i["done"]:
                continue
            out.append({"item": i["text"], "owner": i.get("owner") or "", "due": i.get("due") or "", "done": i["done"],
                        "recording": e["title"], "recording_id": e["id"], "when": local(e.get("recording_at") or "", tz),
                        "link": link(e["id"])})
            if len(out) >= max(1, min(limit, 500)):
                break
        if len(out) >= limit:
            break
    return json.dumps({"count": len(out), "items": out}, ensure_ascii=False)


@server.tool(title="Daily Highlights", annotations=READ)
def get_daily_highlights(ctx: Context, day: str = "", limit: int = 7) -> str:
    """The user's Daily Highlights digests. Give day (YYYY-MM-DD) for one day, or leave it empty for the most recent
    ones (up to limit)."""
    u = who(ctx)
    check_date(day, "day")
    with db() as c:
        if day:
            rows = c.execute("SELECT day, content FROM highlights WHERE user_id=? AND day=?", (u["id"], day)).fetchall()
        else:
            rows = c.execute("SELECT day, content FROM highlights WHERE user_id=? ORDER BY day DESC LIMIT ?",
                             (u["id"], max(1, min(limit, 60)))).fetchall()
    return json.dumps({"highlights": [{"day": r["day"], "content": r["content"]} for r in rows],
                       "note": "" if rows else "No highlights yet for that range. They're written in Pocket Library "
                                               "(Highlights tab or Settings)."}, ensure_ascii=False)


@server.tool(title="Library overview", annotations=READ)
def library_overview(ctx: Context) -> str:
    """Overview of the user's library: number of recordings, date range, total hours, tags and the most frequent
    speakers. Good first call for broad questions."""
    u = who(ctx)
    tz = ZoneInfo(user_settings(u["id"])["timezone"])
    es = entries(u)
    from collections import Counter
    spk = Counter(s for e in es for s in e["speakers"])
    tags = Counter(t["name"] for e in es for t in e["tags"] if t["name"])
    return json.dumps({"user": u["username"], "recordings": len(es),
                       "first": local(es[-1]["recording_at"], tz, "%Y-%m-%d") if es else None,
                       "latest": local(es[0]["recording_at"], tz, "%Y-%m-%d") if es else None,
                       "hours": round(sum((e.get("duration") or 0) for e in es) / 3600, 1),
                       "tags": dict(tags.most_common(30)), "speakers": dict(spk.most_common(30)),
                       "time_zone": str(tz)}, ensure_ascii=False)


@server.tool(title="List people", annotations=READ)
def list_people(ctx: Context) -> str:
    """List the people known in the user's People directory, with notes and how many recordings they appear in."""
    u = who(ctx)
    from .voices import people
    ps = people(u["id"])
    es = entries(u)
    counts = {}
    for e in es:
        for sp in e["speakers"]:
            k = sp.strip().lower()
            counts[k] = counts.get(k, 0) + 1
    out = [{"name": p["name"], "note": p.get("note") or "", "last_heard": p.get("last_heard"),
            "recordings": counts.get(p["name"].strip().lower(), 0)} for p in ps]
    return json.dumps({"count": len(out), "people": out}, ensure_ascii=False)


@server.tool(title="Person history", annotations=READ)
def get_person_history(name: str, ctx: Context, limit: int = 15) -> str:
    """Recent recordings featuring a specific person plus open action items tied to them. Ideal for meeting prep."""
    u = who(ctx)
    tz = ZoneInfo(user_settings(u["id"])["timezone"])
    es = entries(u, speaker=name)[:max(1, min(limit, 50))]
    nl = name.strip().lower()
    open_items = []
    for e in es:
        _, folder, rec, _ = load(u, e["id"])
        for i in action_items(folder, rec, uid=u["id"], rec_id=e["id"]):
            if not i["done"] and (nl in (i.get("owner") or "").lower() or nl in (i.get("text") or "").lower()):
                open_items.append({"item": i["text"], "owner": i.get("owner") or "", "due": i.get("due") or "",
                                   "recording": e["title"], "when": local(e.get("recording_at") or "", tz)})
    return json.dumps({
        "person": name,
        "recordings": [{**meta(e, tz), "preview": (e.get("preview") or "")[:240]} for e in es],
        "open_action_items": open_items,
    }, ensure_ascii=False)


@server.tool(title="Get recording notes", annotations=READ)
def get_recording_notes(recording_id: str, ctx: Context) -> str:
    """Read the user's private notes, custom tags and pinned status for a recording."""
    u = who(ctx)
    try:
        e, _, _, _ = load(u, recording_id)
    except Exception:
        raise ToolError(f"No recording with id {recording_id!r}.")
    from .meta import get_note, is_pinned, local_tags
    return json.dumps({
        "recording_id": recording_id,
        "title": e["title"],
        "pinned": is_pinned(u["id"], recording_id),
        "note": get_note(u["id"], recording_id),
        "local_tags": [t["name"] for t in local_tags(u["id"], recording_id)],
    }, ensure_ascii=False)


@server.prompt(title="Meeting prep")
def meeting_prep(person: str) -> str:
    """Prepare a briefing before meeting someone using your past recordings and open commitments."""
    return (f"Use get_person_history for {person!r} and get_recording on the 2-3 most recent calls with them. "
            f"Write a concise meeting prep brief covering: context, open action items, recent decisions, and "
            f"suggested questions to ask.")


@server.prompt(title="Weekly recap")
def weekly_recap(days: int = 7) -> str:
    """Summarize your recordings, decisions, and open follow-ups from the past week."""
    return (f"Use list_recordings and get_daily_highlights for the last {days} days, plus get_action_items (open_only=true). "
            f"Write an executive weekly recap organized by theme, decisions made, and open commitments.")


@server.prompt(title="Open commitments")
def open_commitments() -> str:
    """List everything you or others committed to across recent recordings."""
    return ("Call get_action_items with open_only=true and group the results by owner and urgency, "
            "citing each recording title and date.")


mcp_app = server.streamable_http_app(
    streamable_http_path="/mcp", stateless_http=True, json_response=True,
    # every request must carry the user's token, which a browser can't attach, so DNS-rebinding protection
    # (which would reject your real hostname) isn't needed
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False))


class MCPGate:
    """ASGI wrapper: /mcp goes to the MCP app after a token check; everything else to FastAPI."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["path"].rstrip("/") == "/mcp":
            headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
            if scope["method"] != "OPTIONS" and not token_user(bearer(headers)):
                body = json.dumps({"error": "unauthorized", "message": "Connect from Claude (it signs in with OAuth), "
                                   "or send Authorization: Bearer <token> from Settings → Claude connector."}).encode()
                # Tell Claude where to sign in (RFC 9728), so adding the connector by URL works.
                from .delivery import public_url
                proto = headers.get("x-forwarded-proto") or ("https" if scope.get("scheme") == "https" else "http")
                base = public_url() or f"{proto}://{headers.get('x-forwarded-host') or headers.get('host', 'localhost')}"
                meta = f'Bearer resource_metadata="{base}/.well-known/oauth-protected-resource", scope="library:read"'
                await send({"type": "http.response.start", "status": 401,
                            "headers": [(b"content-type", b"application/json"), (b"www-authenticate", meta.encode())]})
                await send({"type": "http.response.body", "body": body})
                return
            scope = {**scope, "path": "/mcp", "raw_path": b"/mcp"}
            await mcp_app(scope, receive, send)
            return
        await self.app(scope, receive, send)
