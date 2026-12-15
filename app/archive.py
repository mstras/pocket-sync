"""Archive: hide a recording from the library list without deleting it (like Gmail).

Archived recordings stay searchable, and Ask, Highlights, exports and the Claude connector still use them.
They're listed in the Archived view, where they can be moved back.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request

from .main import INDEX, db, entry_or_404, json_body, log, require_user

router = APIRouter()


def init_archive_tables():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS archived (
            user_id INTEGER, rec_id TEXT, archived_at TEXT, PRIMARY KEY (user_id, rec_id))""")


def archived_ids(uid: int) -> set[str]:
    with db() as c:
        return {r[0] for r in c.execute("SELECT rec_id FROM archived WHERE user_id=?", (uid,))}


def is_archived(uid: int, rec_id: str) -> bool:
    with db() as c:
        return c.execute("SELECT 1 FROM archived WHERE user_id=? AND rec_id=?", (uid, rec_id)).fetchone() is not None


def unarchive_quietly(uid: int, rec_id: str):
    """Deleting a recording takes it out of the archive, so restoring it brings it back to the library."""
    with db() as c:
        c.execute("DELETE FROM archived WHERE user_id=? AND rec_id=?", (uid, rec_id))


def set_archived(u: dict, ids: list[str], archived: bool) -> int:
    now = datetime.now(timezone.utc).isoformat()
    n = 0
    with db() as c:
        for rec_id in ids:
            if (u["id"], rec_id) not in INDEX:
                continue
            if archived:
                c.execute("INSERT OR IGNORE INTO archived VALUES (?,?,?)", (u["id"], rec_id, now))
            else:
                c.execute("DELETE FROM archived WHERE user_id=? AND rec_id=?", (u["id"], rec_id))
            n += 1
    log.info("[%s] %s %d recording(s)", u["username"], "archived" if archived else "unarchived", n)
    return n


@router.post("/api/recordings/archive")
async def api_archive(request: Request):
    u = require_user(request)
    body = await json_body(request)
    ids = [str(i) for i in (body.get("ids") or [])][:500]
    if not ids:
        raise HTTPException(400, "no recordings given")
    n = set_archived(u, ids, bool(body.get("archived", True)))
    if not n:
        raise HTTPException(404, "recording not found")
    return {"ok": True, "changed": n}


@router.post("/api/recordings/{rec_id}/archive")
async def api_archive_one(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    set_archived(u, [rec_id], True)
    return {"ok": True}


@router.delete("/api/recordings/{rec_id}/archive")
async def api_unarchive_one(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    set_archived(u, [rec_id], False)
    return {"ok": True}
