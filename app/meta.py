"""Per-recording metadata that lives outside Pocket's data so syncs never overwrite it:
- Pinned / starred recordings
- Private notes (Markdown / plain text)
- Local custom tags (merged with Pocket's tags in the UI and search)
- Per-segment transcript corrections & speaker reassignments (stored in folder/edits.json)
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from .main import INDEX, db, entry_or_404, json_body, log, require_user
from .render import edits_map, segments, write_text

router = APIRouter()
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{3,8}$")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_meta_tables():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS recording_pins (
            user_id INTEGER, rec_id TEXT, pinned_at TEXT,
            PRIMARY KEY (user_id, rec_id));
        CREATE TABLE IF NOT EXISTS recording_notes (
            user_id INTEGER, rec_id TEXT, note TEXT, updated_at TEXT,
            PRIMARY KEY (user_id, rec_id));
        CREATE TABLE IF NOT EXISTS recording_tags (
            user_id INTEGER, rec_id TEXT, name TEXT, color TEXT DEFAULT '#6b7280', created_at TEXT,
            PRIMARY KEY (user_id, rec_id, name COLLATE NOCASE));
        """)


def pinned_ids(uid: int) -> set[str]:
    try:
        with db() as c:
            return {r[0] for r in c.execute("SELECT rec_id FROM recording_pins WHERE user_id=?", (uid,))}
    except Exception:
        return set()


def is_pinned(uid: int, rec_id: str) -> bool:
    try:
        with db() as c:
            return c.execute("SELECT 1 FROM recording_pins WHERE user_id=? AND rec_id=?", (uid, rec_id)).fetchone() is not None
    except Exception:
        return False


def get_note(uid: int, rec_id: str) -> str:
    try:
        with db() as c:
            r = c.execute("SELECT note FROM recording_notes WHERE user_id=? AND rec_id=?", (uid, rec_id)).fetchone()
        return r["note"] if r else ""
    except Exception:
        return ""


def local_tags(uid: int, rec_id: str) -> list[dict]:
    try:
        with db() as c:
            rows = c.execute("SELECT name, color FROM recording_tags WHERE user_id=? AND rec_id=? ORDER BY name COLLATE NOCASE",
                             (uid, rec_id)).fetchall()
        return [{"name": r["name"], "color": r["color"] or "#6b7280", "local": True} for r in rows]
    except Exception:
        return []


def forget_meta(uid: int, rec_id: str):
    with db() as c:
        c.execute("DELETE FROM recording_pins WHERE user_id=? AND rec_id=?", (uid, rec_id))
        c.execute("DELETE FROM recording_notes WHERE user_id=? AND rec_id=?", (uid, rec_id))
        c.execute("DELETE FROM recording_tags WHERE user_id=? AND rec_id=?", (uid, rec_id))


def _reindex(uid: int, rec_id: str):
    from .main import index_folder
    e = INDEX.get((uid, rec_id))
    if e:
        index_folder(uid, Path(e["_folder"]))


# ---------------------------------------------------------------- pin endpoints
@router.post("/api/recordings/{rec_id}/pin")
async def api_pin(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    with db() as c:
        c.execute("INSERT OR IGNORE INTO recording_pins VALUES (?,?,?)", (u["id"], rec_id, now_iso()))
    _reindex(u["id"], rec_id)
    return {"ok": True, "pinned": True}


@router.delete("/api/recordings/{rec_id}/pin")
async def api_unpin(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    with db() as c:
        c.execute("DELETE FROM recording_pins WHERE user_id=? AND rec_id=?", (u["id"], rec_id))
    _reindex(u["id"], rec_id)
    return {"ok": True, "pinned": False}


# ---------------------------------------------------------------- notes endpoints
@router.get("/api/recordings/{rec_id}/note")
async def api_note_get(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    return {"note": get_note(u["id"], rec_id)}


@router.put("/api/recordings/{rec_id}/note")
async def api_note_put(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    body = await json_body(request)
    note = str(body.get("note") or "")[:50000]
    with db() as c:
        if note.strip():
            c.execute("""INSERT INTO recording_notes (user_id, rec_id, note, updated_at) VALUES (?,?,?,?)
                         ON CONFLICT(user_id, rec_id) DO UPDATE SET note=excluded.note, updated_at=excluded.updated_at""",
                      (u["id"], rec_id, note, now_iso()))
        else:
            c.execute("DELETE FROM recording_notes WHERE user_id=? AND rec_id=?", (u["id"], rec_id))
    _reindex(u["id"], rec_id)
    return {"ok": True, "note": note}


# ---------------------------------------------------------------- local tags endpoints
@router.post("/api/recordings/{rec_id}/tags")
async def api_tag_add(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    body = await json_body(request)
    name = " ".join(str(body.get("name") or "").split())[:40]
    if not name:
        raise HTTPException(400, "Enter a tag name")
    color = str(body.get("color") or "#6b7280").strip()
    if not COLOR_RE.match(color):
        color = "#6b7280"
    with db() as c:
        c.execute("""INSERT INTO recording_tags (user_id, rec_id, name, color, created_at) VALUES (?,?,?,?,?)
                     ON CONFLICT(user_id, rec_id, name COLLATE NOCASE) DO UPDATE SET color=excluded.color""",
                  (u["id"], rec_id, name, color, now_iso()))
    _reindex(u["id"], rec_id)
    return {"ok": True, "tags": INDEX[(u["id"], rec_id)]["tags"]}


@router.delete("/api/recordings/{rec_id}/tags/{name}")
async def api_tag_delete(request: Request, rec_id: str, name: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    with db() as c:
        c.execute("DELETE FROM recording_tags WHERE user_id=? AND rec_id=? AND name=? COLLATE NOCASE",
                  (u["id"], rec_id, name.strip()))
    _reindex(u["id"], rec_id)
    return {"ok": True, "tags": INDEX[(u["id"], rec_id)]["tags"]}


# ---------------------------------------------------------------- transcript segment edits
@router.put("/api/recordings/{rec_id}/segments/{idx}")
async def api_segment_edit(request: Request, rec_id: str, idx: int):
    """Correct a single transcript segment's text and/or reassign its speaker."""
    u = require_user(request)
    e = entry_or_404(u, rec_id)
    folder = Path(e["_folder"])
    rec = json.loads((folder / "recording.json").read_text(encoding="utf-8"))
    raw_segs = segments(rec)
    if idx < 0 or idx >= len(raw_segs):
        raise HTTPException(404, "segment not found")
    body = await json_body(request)
    edits = edits_map(folder)
    cur = dict(edits.get(str(idx)) or {})
    if "text" in body:
        txt = str(body.get("text") or "").strip()
        if not txt:
            raise HTTPException(400, "Transcript text cannot be empty")
        cur["text"] = txt[:10000]
    if "speaker" in body:
        spk = str(body.get("speaker") or "").strip()[:60]
        if spk:
            cur["speaker"] = spk
        else:
            cur.pop("speaker", None)
    if cur:
        edits[str(idx)] = cur
    else:
        edits.pop(str(idx), None)
    write_text(folder / "edits.json", json.dumps(edits, indent=2, ensure_ascii=False))
    _reindex(u["id"], rec_id)
    log.info("[%s] edited segment %d of %s", u["username"], idx, rec_id)
    from .render import named_segments
    segs = named_segments(rec, folder)
    return {"ok": True, "segment": segs[idx], "speakers": INDEX[(u["id"], rec_id)]["speakers"]}


@router.delete("/api/recordings/{rec_id}/segments/{idx}")
async def api_segment_revert(request: Request, rec_id: str, idx: int):
    """Revert a single transcript segment back to its original text & speaker."""
    u = require_user(request)
    e = entry_or_404(u, rec_id)
    folder = Path(e["_folder"])
    edits = edits_map(folder)
    edits.pop(str(idx), None)
    p = folder / "edits.json"
    if edits:
        write_text(p, json.dumps(edits, indent=2, ensure_ascii=False))
    elif p.exists():
        p.unlink(missing_ok=True)
    _reindex(u["id"], rec_id)
    rec = json.loads((folder / "recording.json").read_text(encoding="utf-8"))
    from .render import named_segments
    segs = named_segments(rec, folder)
    return {"ok": True, "segment": segs[idx] if 0 <= idx < len(segs) else None}
