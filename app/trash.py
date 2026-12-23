"""Deleting recordings from Pocket Library.

Pocket's public API has no delete endpoint, so deleting here removes the copy on this server only.
A tombstone stops the next sync from downloading it again. Deleted recordings go to Trash first
(restorable for TRASH_DAYS days), then are removed for good; the tombstone stays so it never comes back
unless the user chooses "Sync again from Pocket".
"""
from __future__ import annotations

import json
import os
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from .main import INDEX, db, entry_or_404, find_audio, get_user, index_folder, json_body, log, put_state, \
    require_user, spawn, user_dir

router = APIRouter()
TRASH_DAYS = int(os.getenv("TRASH_DAYS", "30"))


def init_trash_tables():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS tombstones (user_id INTEGER, rec_id TEXT, title TEXT,
            recording_at TEXT, duration REAL, deleted_at TEXT, trash_path TEXT, original_path TEXT,
            purged INTEGER DEFAULT 0, PRIMARY KEY (user_id, rec_id))""")


def is_tombstoned(uid: int, rec_id: str) -> bool:
    with db() as c:
        return c.execute("SELECT 1 FROM tombstones WHERE user_id=? AND rec_id=?", (uid, rec_id)).fetchone() is not None


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def trash_recording(u: dict, rec_id: str) -> dict:
    e = entry_or_404(u, rec_id)
    src = Path(e["_folder"])
    dest = user_dir(u) / "trash" / src.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.move(str(src), str(dest))
    with db() as c:
        c.execute("INSERT OR REPLACE INTO tombstones VALUES (?,?,?,?,?,?,?,?,0)",
                  (u["id"], rec_id, e["title"], e.get("recording_at"), e.get("duration") or 0, now(), str(dest), str(src)))
        c.execute("DELETE FROM recordings WHERE user_id=? AND id=?", (u["id"], rec_id))
    INDEX.pop((u["id"], rec_id), None)
    from .archive import unarchive_quietly
    unarchive_quietly(u["id"], rec_id)
    from .search import remove_recording as remove_search
    remove_search(u["id"], rec_id)
    log.info("[%s] moved %s to trash", u["username"], rec_id)
    return {"id": rec_id, "title": e["title"]}


def forget_related(uid: int, rec_id: str):
    """Chats, sent-item records, notes, tags, pins, action overrides and flags for a recording deleted for good."""
    with db() as c:
        for (cid,) in c.execute("SELECT id FROM chats WHERE user_id=? AND rec_id=?", (uid, rec_id)).fetchall():
            c.execute("DELETE FROM chat_messages WHERE chat_id=?", (cid,))
        c.execute("DELETE FROM chats WHERE user_id=? AND rec_id=?", (uid, rec_id))
        c.execute("DELETE FROM processed WHERE user_id=? AND rec_id=?", (uid, rec_id))
        c.execute("DELETE FROM sent_items WHERE user_id=? AND rec_id=?", (uid, rec_id))
        c.execute("DELETE FROM custom_titles WHERE user_id=? AND rec_id=?", (uid, rec_id))
        c.execute("DELETE FROM action_overrides WHERE user_id=? AND rec_id=?", (uid, rec_id))
    from .shares import forget_shares
    forget_shares(uid, rec_id)
    from .voices import forget_recording
    forget_recording(uid, rec_id)
    from .meta import forget_meta
    forget_meta(uid, rec_id)
    from .search import remove_recording as remove_search
    remove_search(uid, rec_id)


def purge(uid: int, rec_id: str):
    with db() as c:
        row = c.execute("SELECT trash_path FROM tombstones WHERE user_id=? AND rec_id=?", (uid, rec_id)).fetchone()
        if not row:
            raise HTTPException(404, "not in trash")
        if row["trash_path"] and Path(row["trash_path"]).exists():
            shutil.rmtree(row["trash_path"], ignore_errors=True)
        if rec_id.startswith("upl_"):  # uploads can't be downloaded again, so nothing to remember
            c.execute("DELETE FROM tombstones WHERE user_id=? AND rec_id=?", (uid, rec_id))
        else:
            c.execute("UPDATE tombstones SET purged=1, trash_path='' WHERE user_id=? AND rec_id=?", (uid, rec_id))
    forget_related(uid, rec_id)


def restore(u: dict, rec_id: str) -> dict:
    with db() as c:
        row = c.execute("SELECT * FROM tombstones WHERE user_id=? AND rec_id=?", (u["id"], rec_id)).fetchone()
    if not row or row["purged"] or not row["trash_path"] or not Path(row["trash_path"]).exists():
        raise HTTPException(404, "This recording is no longer in Trash")
    dest = Path(row["original_path"])
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.move(row["trash_path"], str(dest))
    rec = json.loads((dest / "recording.json").read_text(encoding="utf-8"))
    with db() as c:
        c.execute("DELETE FROM tombstones WHERE user_id=? AND rec_id=?", (u["id"], rec_id))
    has_gemini = (dest / "transcript.gemini.md").exists()
    put_state(u["id"], rec_id, rec.get("updated_at"), str(dest), find_audio(dest) is not None, has_gemini)
    index_folder(u["id"], dest)
    if rec_id.startswith("upl_") and not ((rec.get("transcript") or {}).get("segments")):
        from .uploads import transcribe  # it was deleted before its transcript was ready
        spawn(transcribe(u["id"], rec_id))
    log.info("[%s] restored %s from trash", u["username"], rec_id)
    return {"id": rec_id, "title": INDEX.get((u["id"], rec_id), {}).get("title") or rec.get("title")}


def purge_expired():
    cutoff = (datetime.now(timezone.utc) - timedelta(days=TRASH_DAYS)).isoformat()
    with db() as c:
        rows = c.execute("SELECT user_id, rec_id FROM tombstones WHERE purged=0 AND deleted_at < ?", (cutoff,)).fetchall()
    for r in rows:
        purge(r["user_id"], r["rec_id"])
        log.info("trash: removed %s for user %s after %s days", r["rec_id"], r["user_id"], TRASH_DAYS)


# ---------------------------------------------------------------- endpoints
@router.delete("/api/recordings/{rec_id}")
async def api_delete(request: Request, rec_id: str):
    u = require_user(request)
    return {"ok": True, **trash_recording(u, rec_id)}


@router.post("/api/recordings/delete")
async def api_delete_many(request: Request):
    u = require_user(request)
    ids = (await json_body(request)).get("ids") or []
    done = [trash_recording(u, i)["id"] for i in ids if (u["id"], i) in INDEX]
    return {"ok": True, "deleted": len(done)}


@router.get("/api/trash")
async def api_trash(request: Request):
    u = require_user(request)
    with db() as c:
        rows = c.execute("SELECT rec_id, title, recording_at, duration, deleted_at, purged FROM tombstones "
                         "WHERE user_id=? ORDER BY deleted_at DESC", (u["id"],)).fetchall()
    items = []
    for r in rows:
        d = dict(r)
        if not d["purged"]:
            gone = datetime.fromisoformat(d["deleted_at"]) + timedelta(days=TRASH_DAYS)
            d["days_left"] = max(0, (gone - datetime.now(timezone.utc)).days)
        items.append(d)
    return {"trash": [i for i in items if not i["purged"]], "deleted_forever": [i for i in items if i["purged"]],
            "trash_days": TRASH_DAYS}


@router.post("/api/trash/{rec_id}/restore")
async def api_restore(request: Request, rec_id: str):
    u = require_user(request)
    return {"ok": True, **restore(u, rec_id)}


@router.delete("/api/trash/{rec_id}")
async def api_purge(request: Request, rec_id: str):
    u = require_user(request)
    purge(u["id"], rec_id)
    return {"ok": True}


@router.delete("/api/trash")
async def api_empty(request: Request):
    u = require_user(request)
    with db() as c:
        ids = [r["rec_id"] for r in c.execute("SELECT rec_id FROM tombstones WHERE user_id=? AND purged=0", (u["id"],))]
    for i in ids:
        purge(u["id"], i)
    return {"ok": True, "removed": len(ids)}


@router.post("/api/trash/{rec_id}/resync")
async def api_allow_resync(request: Request, rec_id: str):
    """Forget a permanent deletion so the next sync downloads the recording from Pocket again."""
    u = require_user(request)
    with db() as c:
        row = c.execute("SELECT purged FROM tombstones WHERE user_id=? AND rec_id=?", (u["id"], rec_id)).fetchone()
        if not row:
            raise HTTPException(404, "not found")
        if not row["purged"]:
            raise HTTPException(400, "It's still in Trash: restore it instead")
        c.execute("DELETE FROM tombstones WHERE user_id=? AND rec_id=?", (u["id"], rec_id))
    if u["pocket_api_key"]:
        from .main import sync_recording
        spawn(sync_recording(get_user(u["id"]), rec_id, force=True))
    return {"ok": True}
