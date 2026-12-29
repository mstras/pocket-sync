"""pocket-sync: mirror Pocket AI recordings to local disk, for one or more users.

Each user links their own Pocket API key (and optionally a webhook secret) and gets
their own library under DATA_DIR/users/<username>/.

Triggers:
  * Pocket webhooks (POST /webhook, HMAC-verified; the signature identifies the user)
  * Periodic poll of /public/recordings for every connected user
"""
from __future__ import annotations

from urllib.parse import quote
import asyncio
import hashlib
import hmac
import json
import logging
import mimetypes
import os
import re
import secrets
import shutil
import sqlite3
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse

from . import __version__
from .render import (find_audio, folder_for, gemini_transcribe_sync, named_segments, render_summaries,
                     render_transcript, segments, write_text)

# ---------------------------------------------------------------- config
API_BASE = os.getenv("POCKET_API_BASE", "https://public.heypocketai.com/api/v1").rstrip("/")
DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
POLL_MINUTES = int(os.getenv("POLL_INTERVAL_MINUTES", "30"))
BACKFILL_DAYS = int(os.getenv("BACKFILL_DAYS", "3650"))
DOWNLOAD_AUDIO = os.getenv("DOWNLOAD_AUDIO", "true").lower() == "true"
TRANSCRIBE_WITH = os.getenv("TRANSCRIBE_WITH", "pocket").lower()  # pocket | gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
INBOX_DIR = os.getenv("INBOX_DIR", "")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
SESSION_DAYS = int(os.getenv("SESSION_DAYS", "30"))
ALLOW_UNSIGNED = os.getenv("ALLOW_UNSIGNED_WEBHOOKS", "false").lower() == "true"
# Only used once, to create the first admin (and migrate a single-user install into it)
BOOT_USER = os.getenv("ADMIN_USERNAME", "admin").lower()
BOOT_PASSWORD = os.getenv("UI_PASSWORD", "")
BOOT_API_KEY = os.getenv("POCKET_API_KEY", "")
BOOT_WEBHOOK_SECRET = os.getenv("POCKET_WEBHOOK_SECRET", "")

STATIC_DIR = Path(__file__).parent / "static"
DB_PATH = DATA_DIR / "state.db"
USERS_DIR = DATA_DIR / "users"
MAX_TS_SKEW_MS = 5 * 60 * 1000
USERNAME_RE = re.compile(r"^[a-z0-9][a-z0-9_.-]{1,31}$")

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pocket-sync")
logging.getLogger("httpx").setLevel(logging.WARNING)  # don't log every outgoing request

# ---------------------------------------------------------------- database
def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=15000")
    return conn


def init_db():
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA synchronous=NORMAL")
        c.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL,
            pw_hash TEXT NOT NULL, is_admin INTEGER DEFAULT 0,
            pocket_api_key TEXT DEFAULT '', webhook_secret TEXT DEFAULT '',
            created_at TEXT)""")
        c.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
        c.execute("CREATE TABLE IF NOT EXISTS deliveries (key TEXT PRIMARY KEY, at TEXT)")
        cols = [r[1] for r in c.execute("PRAGMA table_info(recordings)")]
        if cols and "user_id" not in cols:
            c.execute("ALTER TABLE recordings RENAME TO recordings_v1")  # migrated in bootstrap()
        c.execute("""CREATE TABLE IF NOT EXISTS custom_titles (
            user_id INTEGER, rec_id TEXT, title TEXT, updated_at TEXT, PRIMARY KEY (user_id, rec_id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS recordings (
            user_id INTEGER NOT NULL, id TEXT NOT NULL, updated_at TEXT, folder TEXT,
            has_audio INTEGER DEFAULT 0, gemini_done INTEGER DEFAULT 0, synced_at TEXT,
            PRIMARY KEY (user_id, id))""")


def setting(key: str, default_factory=None) -> str | None:
    with db() as c:
        row = c.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        if row:
            return row[0]
        if default_factory is None:
            return None
        val = default_factory()
        c.execute("INSERT INTO settings VALUES (?,?)", (key, val))
        return val


def get_state(uid: int, rec_id: str):
    with db() as c:
        return c.execute("SELECT * FROM recordings WHERE user_id=? AND id=?", (uid, rec_id)).fetchone()


def put_state(uid, rec_id, updated_at, folder, has_audio, gemini_done):
    with db() as c:
        c.execute("""INSERT INTO recordings VALUES (?,?,?,?,?,?,?)
            ON CONFLICT(user_id, id) DO UPDATE SET updated_at=excluded.updated_at, folder=excluded.folder,
            has_audio=excluded.has_audio, gemini_done=excluded.gemini_done, synced_at=excluded.synced_at""",
                  (uid, rec_id, updated_at, folder, int(has_audio), int(gemini_done),
                   datetime.now(timezone.utc).isoformat()))


def seen_delivery(key: str) -> bool:
    with db() as c:
        try:
            c.execute("INSERT INTO deliveries VALUES (?,?)", (key, datetime.now(timezone.utc).isoformat()))
            c.execute("DELETE FROM deliveries WHERE at < ?",
                      ((datetime.now(timezone.utc) - timedelta(days=7)).isoformat(),))
            return False
        except sqlite3.IntegrityError:
            return True

# ---------------------------------------------------------------- users
def hash_pw(pw: str) -> str:
    salt = os.urandom(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt${salt.hex()}${h.hex()}"


def check_pw(pw: str, stored: str) -> bool:
    try:
        _, salt, h = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(got.hex(), h)
    except Exception:
        return False


def get_user(uid) -> dict | None:
    with db() as c:
        row = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
    return dict(row) if row else None


def get_user_by_name(name: str) -> dict | None:
    with db() as c:
        row = c.execute("SELECT * FROM users WHERE username=?", (name.lower(),)).fetchone()
    return dict(row) if row else None


def all_users() -> list[dict]:
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM users ORDER BY username")]


def create_user(username: str, password: str, is_admin: bool = False,
                api_key: str = "", webhook_secret: str = "", check_length: bool = True) -> dict:
    username = username.strip().lower()
    if not USERNAME_RE.match(username):
        raise HTTPException(400, "Username must be 2–32 characters: lowercase letters, numbers, . _ -")
    if check_length and len(password) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")
    if get_user_by_name(username):
        raise HTTPException(409, "That username is taken")
    with db() as c:
        c.execute("""INSERT INTO users (username, pw_hash, is_admin, pocket_api_key, webhook_secret, created_at)
                     VALUES (?,?,?,?,?,?)""", (username, hash_pw(password), int(is_admin), api_key,
                                                webhook_secret, datetime.now(timezone.utc).isoformat()))
    user = get_user_by_name(username)
    rec_root(user).mkdir(parents=True, exist_ok=True)
    return user


def user_dir(u: dict) -> Path:
    return USERS_DIR / u["username"]


def rec_root(u: dict) -> Path:
    return user_dir(u) / "recordings"


def key_hint(key: str) -> str:
    return f"{key[:3]}…{key[-4:]}" if len(key) > 10 else ("set" if key else "")


def user_public(u: dict) -> dict:
    return {"id": u["id"], "username": u["username"], "is_admin": bool(u["is_admin"]),
            "pocket_connected": bool(u["pocket_api_key"]), "api_key_hint": key_hint(u["pocket_api_key"]),
            "webhook_secret_set": bool(u["webhook_secret"]), "created_at": u["created_at"],
            "recordings": sum(1 for (uid, _) in INDEX if uid == u["id"])}


def bootstrap():
    """Create the first admin, and move a single-user install's data into it."""
    if all_users():
        return
    password = BOOT_PASSWORD or secrets.token_urlsafe(12)
    admin = create_user(BOOT_USER, password, is_admin=True, api_key=BOOT_API_KEY,
                        webhook_secret=BOOT_WEBHOOK_SECRET, check_length=False)
    if BOOT_PASSWORD:
        log.info("Created admin user '%s' with the password from UI_PASSWORD", BOOT_USER)
    else:
        log.warning("Created admin user '%s' with password: %s  (change it under Settings)", BOOT_USER, password)
    # single-user layout: DATA_DIR/recordings and DATA_DIR/deleted
    for name in ("recordings", "deleted"):
        old = DATA_DIR / name
        if old.is_dir():
            dest = user_dir(admin) / name
            if dest.exists() and not any(dest.iterdir()):
                dest.rmdir()
            shutil.move(str(old), str(dest))
            log.info("moved %s -> %s", old, dest)
    with db() as c:
        if c.execute("SELECT name FROM sqlite_master WHERE name='recordings_v1'").fetchone():
            old_root, new_root = str(DATA_DIR / "recordings"), str(rec_root(admin))
            for r in c.execute("SELECT * FROM recordings_v1").fetchall():
                folder = (r["folder"] or "").replace(old_root, new_root, 1)
                c.execute("INSERT OR REPLACE INTO recordings VALUES (?,?,?,?,?,?,?)",
                          (admin["id"], r["id"], r["updated_at"], folder, r["has_audio"],
                           r["gemini_done"], r["synced_at"]))
            c.execute("DROP TABLE recordings_v1")
            log.info("migrated existing recordings to user '%s'", admin["username"])

# ---------------------------------------------------------------- pocket api
client: httpx.AsyncClient | None = None


class PocketAuthError(RuntimeError):
    pass


async def api_get(u: dict, path: str, params: dict | None = None) -> dict:
    if not u.get("pocket_api_key"):
        raise PocketAuthError("no Pocket API key")
    for attempt in range(5):
        r = await client.get(f"{API_BASE}{path}", params=params,
                             headers={"Authorization": f"Bearer {u['pocket_api_key']}"})
        if r.status_code == 429:
            wait = int(r.headers.get("Retry-After", 2 ** attempt * 5))
            log.warning("[%s] rate limited, sleeping %ss", u["username"], wait)
            await asyncio.sleep(wait)
            continue
        if r.status_code in (401, 403):
            raise PocketAuthError("Pocket rejected the API key")
        r.raise_for_status()
        body = r.json()
        if not body.get("success", True):
            raise RuntimeError(f"{path}: {body.get('error_code')} {body.get('error')}")
        return body
    raise RuntimeError(f"{path}: rate limited too many times")


async def list_all_recordings(u: dict, start_date: str | None = None):
    page = 1
    while True:
        params = {"page": page, "limit": 100}
        if start_date:
            params["start_date"] = start_date
        body = await api_get(u, "/public/recordings", params)
        for rec in body.get("data") or []:
            yield rec
        if not (body.get("pagination") or {}).get("has_more"):
            break
        page += 1


async def download_audio(u: dict, rec_id: str, folder: Path) -> Path | None:
    body = await api_get(u, f"/public/recordings/{rec_id}/audio-url", {"expires_in": 3600})
    data = body.get("data")
    url = data if isinstance(data, str) else (data or {}).get("url") or (data or {}).get("audio_url") \
        or (data or {}).get("download_url") or (data or {}).get("signed_url")
    if not url:
        log.warning("%s: no audio URL in response: %s", rec_id, json.dumps(body)[:300])
        return None
    async with httpx.AsyncClient(timeout=600, follow_redirects=True) as dl:  # no auth header on S3
        async with dl.stream("GET", url) as r:
            r.raise_for_status()
            ctype = r.headers.get("content-type", "").split(";")[0]
            ext = mimetypes.guess_extension(ctype) if ctype and ctype != "application/octet-stream" else None
            if not ext:
                m = re.search(r"\.(m4a|mp3|wav|ogg|opus|aac|webm|flac|mp4)(?:\?|$)", url, re.I)
                ext = f".{m.group(1).lower()}" if m else ".audio"
            ext = {".mp4a": ".m4a", ".mpga": ".mp3"}.get(ext, ext)
            dest = folder / f"audio{ext}"
            tmp = dest.with_suffix(dest.suffix + ".part")
            with tmp.open("wb") as f:
                async for chunk in r.aiter_bytes(1 << 20):
                    f.write(chunk)
            tmp.replace(dest)
    return dest


async def run_gemini(rec: dict, folder: Path, audio: Path):
    from . import ai
    cfg = ai.config()
    key = ai.gemini_api_key(cfg)
    log.info("%s: transcribing with %s", rec.get("id"), cfg["gemini_model"])
    text = await asyncio.to_thread(gemini_transcribe_sync, audio, key, cfg["gemini_model"],
                                   ai.fallback_models(cfg)[1:])
    write_text(folder / "transcript.gemini.md", f"# {rec.get('title') or 'Untitled'}\n\n{text}")

# ---------------------------------------------------------------- sync engine
locks: dict[tuple, asyncio.Lock] = {}


async def sync_recording(u: dict, rec_id: str, force: bool = False, listed: dict | None = None):
    uid = u["id"]
    from .trash import is_tombstoned
    if is_tombstoned(uid, rec_id):
        return  # the user deleted it here; don't download it again
    if len(locks) > 500:
        for k in [k for k, lk in list(locks.items()) if not lk.locked()]:
            locks.pop(k, None)
    async with locks.setdefault((uid, rec_id), asyncio.Lock()):
        state = get_state(uid, rec_id)
        audio_ok = not DOWNLOAD_AUDIO or (state and state["has_audio"] and state["folder"]
                                          and find_audio(Path(state["folder"])) is not None)
        if listed and state and not force and state["updated_at"] == listed.get("updated_at") and audio_ok:
            return
        rec = (await api_get(u, f"/public/recordings/{rec_id}",
                             {"include_transcript": "true", "include_summarizations": "true"}))["data"]
        folder = folder_for(rec_root(u), rec)
        if state and state["folder"] and Path(state["folder"]) != folder and Path(state["folder"]).exists():
            folder.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(state["folder"], folder)  # title changed -> rename folder
        folder.mkdir(parents=True, exist_ok=True)

        write_text(folder / "recording.json", json.dumps(rec, indent=2, ensure_ascii=False))
        write_text(folder / "transcript.md", render_transcript(rec))
        write_text(folder / "summary.md", render_summaries(rec))

        audio = find_audio(folder)
        if DOWNLOAD_AUDIO and not audio:
            try:
                audio = await download_audio(u, rec_id, folder)
                if audio and INBOX_DIR:
                    Path(INBOX_DIR).mkdir(parents=True, exist_ok=True)
                    shutil.copy2(audio, Path(INBOX_DIR) / f"{u['username']}_{folder.name}{audio.suffix}")
            except Exception as e:
                log.warning("[%s] %s: audio download failed: %s", u["username"], rec_id, e)

        from . import ai
        gemini_done = bool(state and state["gemini_done"])
        if TRANSCRIBE_WITH == "gemini" and audio and not gemini_done and ai.gemini_api_key():
            try:
                await run_gemini(rec, folder, audio)
                gemini_done = True
            except Exception as e:
                log.warning("[%s] %s: gemini transcription failed: %s", u["username"], rec_id, e)

        put_state(uid, rec_id, rec.get("updated_at"), str(folder), bool(audio), gemini_done)
        index_folder(uid, folder)
        from .features import post_sync
        spawn(post_sync(u["id"], rec_id))
        log.info("[%s] synced %s -> %s", u["username"], rec_id, folder.relative_to(DATA_DIR))


def remove_recording(u: dict, rec_id: str):
    state = get_state(u["id"], rec_id)
    if state and state["folder"] and Path(state["folder"]).exists():
        dest = user_dir(u) / "deleted" / Path(state["folder"]).name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            dest = dest.with_name(f"{dest.name}_{int(time.time())}")
        shutil.move(state["folder"], dest)  # keep a copy; never hard-delete
        log.info("[%s] %s deleted in Pocket; moved local copy to %s", u["username"], rec_id, dest)
    INDEX.pop((u["id"], rec_id), None)
    with db() as c:
        c.execute("DELETE FROM recordings WHERE user_id=? AND id=?", (u["id"], rec_id))
    from .archive import unarchive_quietly
    unarchive_quietly(u["id"], rec_id)
    from .trash import forget_related
    forget_related(u["id"], rec_id)


poll_status: dict[int, dict] = defaultdict(dict)


async def poll_user(u: dict, full: bool = False):
    start = (datetime.now(timezone.utc) - timedelta(days=BACKFILL_DAYS if full else 7)).strftime("%Y-%m-%d")
    n = 0
    try:
        async for rec in list_all_recordings(u, start):
            try:
                await sync_recording(u, rec["id"], listed=rec)
                n += 1
            except PocketAuthError:
                raise
            except Exception as e:
                log.error("[%s] %s: sync failed: %s", u["username"], rec.get("id"), e)
        poll_status[u["id"]] = {"at": datetime.now(timezone.utc).isoformat(), "ok": True, "checked": n}
        log.info("[%s] poll complete (%s recordings checked)", u["username"], n)
    except Exception as e:
        poll_status[u["id"]] = {"at": datetime.now(timezone.utc).isoformat(), "ok": False, "error": str(e)}
        log.error("[%s] poll failed: %s", u["username"], e)


backfilled: set[int] = set()


async def poller():
    while True:
        for u in all_users():
            if u["pocket_api_key"]:
                await poll_user(u, full=u["id"] not in backfilled)
                backfilled.add(u["id"])
        await asyncio.sleep(POLL_MINUTES * 60)

# ---------------------------------------------------------------- library index
INDEX: dict[tuple[int, str], dict] = {}


def custom_title(uid: int, rec_id: str) -> str | None:
    """A name you gave the recording. Stored apart from Pocket's data, so syncing never overwrites it."""
    try:
        with db() as c:
            r = c.execute("SELECT title FROM custom_titles WHERE user_id=? AND rec_id=?", (uid, rec_id)).fetchone()
        return r["title"] if r else None
    except sqlite3.OperationalError:  # table not created yet (first start)
        return None


def index_folder(uid: int, folder: Path):
    try:
        rec = json.loads((folder / "recording.json").read_text(encoding="utf-8"))
    except Exception:
        return
    original = rec.get("title") or "Untitled"
    mine = custom_title(uid, rec["id"])
    segs = named_segments(rec, folder)
    summary = (folder / "summary.md").read_text(encoding="utf-8") if (folder / "summary.md").exists() else ""
    extra = " ".join(p.read_text(encoding="utf-8") for p in (folder / "summaries").glob("*.md")) \
        if (folder / "summaries").is_dir() else ""
    speakers = sorted({s["speaker"] for s in segs})
    from .meta import get_note, is_pinned, local_tags
    pocket_tags = [{"name": t.get("name"), "color": t.get("color")} for t in rec.get("tags") or [] if t.get("name")]
    seen_tags = {t["name"].lower() for t in pocket_tags}
    merged_tags = list(pocket_tags)
    for lt in local_tags(uid, rec["id"]):
        if lt["name"].lower() not in seen_tags:
            merged_tags.append(lt)
            seen_tags.add(lt["name"].lower())
    note = get_note(uid, rec["id"])
    pinned = is_pinned(uid, rec["id"])
    title = mine or original
    INDEX[(uid, rec["id"])] = {
        "id": rec["id"], "title": title, "original_title": original, "renamed": bool(mine),
        "recording_at": rec.get("recording_at") or rec.get("created_at"),
        "duration": rec.get("duration") or 0, "language": rec.get("language"),
        "tags": merged_tags, "pinned": pinned, "has_note": bool(note.strip()),
        "speakers": speakers, "_folder": str(folder),
        "has_audio": find_audio(folder) is not None,
        "has_gemini": (folder / "transcript.gemini.md").exists(),
        "has_summary": bool(summary.strip()) or bool(extra.strip()),
        "has_infographic": (folder / "infographic.json").exists(),
        "source": rec.get("source") or "pocket",
        "transcription": (rec.get("transcription") or {}).get("status") if rec.get("source") == "upload" else None,
        "transcription_error": (rec.get("transcription") or {}).get("error") if rec.get("source") == "upload" else None,
        "_sha256": rec.get("sha256"),
        "preview": next((l.strip() for l in summary.splitlines()[1:] if l.strip() and not l.startswith("#")),
                        segs[0]["text"] if segs else ""),
        "_search": " ".join([mine or "", original, rec.get("file_title") or "", summary, extra, note, " ".join(speakers),
                             " ".join(t["name"] for t in merged_tags),
                             " ".join(s["text"] for s in segs)]).lower(),
    }
    from .search import index_recording
    index_recording(uid, rec["id"], folder, title, (rec.get("recording_at") or rec.get("created_at") or "")[:10],
                    speakers, [t["name"] for t in merged_tags], note=note)


def build_index():
    INDEX.clear()
    for u in all_users():
        for f in rec_root(u).glob("*/*/recording.json"):
            index_folder(u["id"], f.parent)
    log.info("pocket-sync %s", __version__)
    log.info("indexed %s local recordings across %s users", len(INDEX), len(all_users()))


def public(entry: dict) -> dict:
    return {k: v for k, v in entry.items() if not k.startswith("_")}


def entry_or_404(u: dict, rec_id: str) -> dict:
    e = INDEX.get((u["id"], rec_id))
    if not e:
        raise HTTPException(404, "recording not found")
    return e

# ---------------------------------------------------------------- sessions
def _session_key() -> bytes:
    return setting("session_secret", lambda: secrets.token_hex(32)).encode()


def _sig(uid: int, exp: str, pw_hash: str) -> str:
    # pw_hash is mixed in so changing a password signs out every other session
    return hmac.new(_session_key(), f"{uid}.{exp}.{pw_hash}".encode(), hashlib.sha256).hexdigest()


def make_session(u: dict) -> str:
    exp = str(int(time.time()) + SESSION_DAYS * 86400)
    return f"{u['id']}.{exp}.{_sig(u['id'], exp, u['pw_hash'])}"


def current_user(request: Request) -> dict | None:
    parts = request.cookies.get("ps_session", "").split(".")
    if len(parts) != 3 or not parts[0].isdigit() or not parts[1].isdigit() or int(parts[1]) < time.time():
        return None
    u = get_user(int(parts[0]))
    if not u or not hmac.compare_digest(_sig(u["id"], parts[1], u["pw_hash"]), parts[2]):
        return None
    return u


def require_user(request: Request) -> dict:
    u = current_user(request)
    if not u:
        raise HTTPException(401, "login required")
    return u


def require_admin(request: Request) -> dict:
    u = require_user(request)
    if not u["is_admin"]:
        raise HTTPException(403, "admin only")
    return u


def set_session_cookie(resp, request: Request, u: dict):
    secure = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    resp.set_cookie("ps_session", make_session(u), max_age=SESSION_DAYS * 86400,
                    httponly=True, samesite="lax", secure=secure)


async def json_body(request: Request) -> dict:
    # JSON-only bodies on mutating calls: a cross-site form can't send these without a CORS preflight
    if "application/json" not in request.headers.get("content-type", ""):
        raise HTTPException(415, "JSON body required")
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "invalid JSON")
    if not isinstance(body, dict):
        raise HTTPException(400, "JSON object required")
    return body

# ---------------------------------------------------------------- app
@asynccontextmanager
async def lifespan(_: FastAPI):
    global client
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    USERS_DIR.mkdir(parents=True, exist_ok=True)
    init_db()
    from .features import init_feature_tables
    from .delivery import scheduler
    init_feature_tables()
    from .connector import init_connector_tables, mcp_app
    from .trash import init_trash_tables
    init_connector_tables()
    init_trash_tables()
    from .archive import init_archive_tables
    init_archive_tables()
    from .shares import init_share_tables
    init_share_tables()
    from .voices import init_voice_tables
    init_voice_tables()
    from .oauth import init_oauth_tables
    init_oauth_tables()
    from .meta import init_meta_tables
    init_meta_tables()
    from .search import init_search_tables
    init_search_tables()
    from .automations import init_automation_tables
    init_automation_tables()
    bootstrap()
    build_index()
    from .uploads import resume_pending
    resume_pending()
    client = httpx.AsyncClient(timeout=60)
    task = asyncio.create_task(poller())
    sched = asyncio.create_task(scheduler())
    async with mcp_app.router.lifespan_context(mcp_app):  # MCP session manager for the Claude connector
        yield
    task.cancel()
    sched.cancel()
    await client.aclose()


app = FastAPI(title="pocket-sync", version=__version__, lifespan=lifespan)
background: set[asyncio.Task] = set()


def spawn(coro):
    t = asyncio.create_task(coro)
    background.add(t)
    t.add_done_callback(background.discard)

# ---------------------------------------------------------------- webhook
def signature_ok(secret: str, raw: bytes, ts: str, sig: str) -> bool:
    expected = hmac.new(secret.encode(), f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


@app.post("/webhook")
async def webhook(request: Request):
    raw = await request.body()
    ts = request.headers.get("X-HeyPocket-Timestamp")
    sig = request.headers.get("X-HeyPocket-Signature")
    owner = None
    if ts and sig:
        try:
            fresh = abs(time.time() * 1000 - int(ts)) <= MAX_TS_SKEW_MS
        except ValueError:
            fresh = False
        if fresh:  # each user's webhook has its own secret, so the signature tells us whose it is
            owner = next((u for u in all_users()
                          if u["webhook_secret"] and signature_ok(u["webhook_secret"], raw, ts, sig)), None)
    elif ALLOW_UNSIGNED:
        owner = next((u for u in all_users() if u["is_admin"] and u["pocket_api_key"]), None)
    if not owner:
        raise HTTPException(401, "bad signature")
    try:
        payload = json.loads(raw or b"{}")
        if not isinstance(payload, dict):
            raise ValueError("not an object")
    except ValueError:
        raise HTTPException(400, "invalid JSON payload")
    event = payload.get("event", "")
    rec_id = (payload.get("recording") or {}).get("id")
    if not rec_id:
        return {"ok": True, "ignored": "no recording id"}
    if seen_delivery(f"{owner['id']}:{hashlib.sha256(raw).hexdigest()}"):
        return {"ok": True, "duplicate": True}
    log.info("[%s] webhook %s for %s", owner["username"], event, rec_id)
    if event == "recording.deleted":
        remove_recording(owner, rec_id)
    else:
        spawn(sync_recording(owner, rec_id, force=True))  # respond fast; Pocket times out at 30s
    return {"ok": True}

# ---------------------------------------------------------------- login
failed_logins: dict[str, list[float]] = defaultdict(list)


def client_ip(request: Request) -> str:
    return (request.headers.get("x-forwarded-for", "").split(",")[0].strip()
            or (request.client.host if request.client else "?"))


@app.get("/login", response_class=HTMLResponse)
async def login_page():
    return (STATIC_DIR / "login.html").read_text(encoding="utf-8")


@app.post("/login")
async def login(request: Request, username: str = Form(...), password: str = Form(...), next: str = Form("")):
    ip = client_ip(request)
    nxt = next if next.startswith("/") and not next.startswith("//") else ""
    keep = f"&next={quote(nxt, safe='')}" if nxt else ""
    recent = [t for t in failed_logins[ip] if t > time.time() - 600]
    failed_logins[ip] = recent
    if len(failed_logins) > 500:
        cutoff = time.time() - 600
        for k in [k for k, v in list(failed_logins.items()) if not v or max(v) <= cutoff]:
            failed_logins.pop(k, None)
    if len(recent) >= 10:
        return RedirectResponse("/login?error=locked" + keep, status_code=303)
    u = get_user_by_name(username.strip())
    if not u or not check_pw(password, u["pw_hash"]):
        failed_logins[ip].append(time.time())
        await asyncio.sleep(1)
        return RedirectResponse("/login?error=1" + keep, status_code=303)
    failed_logins.pop(ip, None)
    resp = RedirectResponse(nxt or "/", status_code=303)
    set_session_cookie(resp, request, u)
    return resp


@app.post("/logout")
async def logout():
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie("ps_session")
    return resp

# ---------------------------------------------------------------- pages
@app.get("/", response_class=HTMLResponse)
async def index_page(request: Request):
    if not current_user(request):
        return RedirectResponse("/login", status_code=303)
    return (STATIC_DIR / "index.html").read_text(encoding="utf-8")


@app.get("/manifest.webmanifest")
async def manifest():
    return FileResponse(STATIC_DIR / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/healthz")
async def healthz():
    return {"ok": True, "version": __version__, "users": len(all_users()), "recordings": len(INDEX)}

# ---------------------------------------------------------------- account api
@app.get("/api/me")
async def api_me(request: Request):
    u = require_user(request)
    base = str(request.base_url).rstrip("/")
    proto = request.headers.get("x-forwarded-proto")
    if proto:
        base = re.sub(r"^https?", proto, base)
    from . import ai
    return {**user_public(u), "version": __version__, "webhook_url": f"{base}/webhook",
            "gemini_available": bool(ai.gemini_api_key()),
            "transcription_available": ai.transcription_provider()[0] is not None,
            "ai_available": ai.available("summaries"),
            "last_poll": poll_status.get(u["id"])}


@app.put("/api/me/pocket")
async def api_set_pocket(request: Request):
    u = require_user(request)
    body = await json_body(request)
    key = (body.get("api_key") or "").strip()
    secret = body.get("webhook_secret")
    changes = {}
    if key:
        try:
            await api_get({**u, "pocket_api_key": key}, "/public/recordings", {"limit": 1})
        except PocketAuthError:
            raise HTTPException(400, "Pocket didn't accept that API key")
        except Exception as e:
            raise HTTPException(502, f"Couldn't reach Pocket: {e}")
        changes["pocket_api_key"] = key
    if secret is not None:
        changes["webhook_secret"] = secret.strip()
    if changes:
        with db() as c:
            c.execute(f"UPDATE users SET {', '.join(k + '=?' for k in changes)} WHERE id=?",
                      (*changes.values(), u["id"]))
    u = get_user(u["id"])
    if key:
        backfilled.add(u["id"])
        spawn(poll_user(u, full=True))
    return user_public(u)


@app.delete("/api/me/pocket")
async def api_disconnect_pocket(request: Request):
    u = require_user(request)
    with db() as c:
        c.execute("UPDATE users SET pocket_api_key='', webhook_secret='' WHERE id=?", (u["id"],))
    return user_public(get_user(u["id"]))


@app.post("/api/me/password")
async def api_change_password(request: Request):
    u = require_user(request)
    body = await json_body(request)
    if not check_pw(body.get("current") or "", u["pw_hash"]):
        raise HTTPException(400, "Current password is wrong")
    new = body.get("new") or ""
    if len(new) < 8:
        raise HTTPException(400, "New password must be at least 8 characters")
    with db() as c:
        c.execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_pw(new), u["id"]))
    resp = JSONResponse({"ok": True})
    set_session_cookie(resp, request, get_user(u["id"]))  # keep this device signed in
    return resp

# ---------------------------------------------------------------- admin api
@app.get("/api/users")
async def api_users(request: Request):
    require_admin(request)
    return [user_public(u) for u in all_users()]


@app.post("/api/users")
async def api_create_user(request: Request):
    require_admin(request)
    body = await json_body(request)
    u = create_user(body.get("username") or "", body.get("password") or "", bool(body.get("is_admin")))
    log.info("created user %s", u["username"])
    return user_public(u)


@app.patch("/api/users/{uid}")
async def api_update_user(request: Request, uid: int):
    me = require_admin(request)
    body = await json_body(request)
    u = get_user(uid)
    if not u:
        raise HTTPException(404, "user not found")
    with db() as c:
        if "is_admin" in body:
            if uid == me["id"] and not body["is_admin"]:
                raise HTTPException(400, "You can't remove your own admin access")
            c.execute("UPDATE users SET is_admin=? WHERE id=?", (int(bool(body["is_admin"])), uid))
        if body.get("password"):
            if len(body["password"]) < 8:
                raise HTTPException(400, "Password must be at least 8 characters")
            c.execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_pw(body["password"]), uid))
    return user_public(get_user(uid))


@app.delete("/api/users/{uid}")
async def api_delete_user(request: Request, uid: int):
    me = require_admin(request)
    if uid == me["id"]:
        raise HTTPException(400, "You can't delete your own account")
    u = get_user(uid)
    if not u:
        raise HTTPException(404, "user not found")
    with db() as c:
        for (cid,) in c.execute("SELECT id FROM chats WHERE user_id=?", (uid,)).fetchall():
            c.execute("DELETE FROM chat_messages WHERE chat_id=?", (cid,))
        for tbl in ("recordings", "user_settings", "templates", "chats", "processed", "highlights",
                    "integrations", "sent_items", "api_tokens", "oauth_grants", "oauth_codes",
                    "shares", "people", "voiceprints", "archived", "tombstones", "custom_titles",
                    "action_overrides", "recording_pins", "recording_notes", "recording_tags",
                    "outgoing_webhooks", "calendar_feeds"):
            try:
                c.execute(f"DELETE FROM {tbl} WHERE user_id=?", (uid,))
            except sqlite3.OperationalError:
                pass
        c.execute("DELETE FROM users WHERE id=?", (uid,))
    from .search import remove_user
    remove_user(uid)
    for k in [k for k in INDEX if k[0] == uid]:
        INDEX.pop(k)
    if user_dir(u).exists():  # keep their files, out of the way
        dest = DATA_DIR / "removed-users" / f"{u['username']}-{datetime.now():%Y%m%d-%H%M%S}"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(user_dir(u)), str(dest))
        log.info("removed user %s; files kept at %s", u["username"], dest)
    return {"ok": True}

# ---------------------------------------------------------------- recordings api
@app.get("/api/recordings")
async def api_list(request: Request, q: str = "", tag: str = "", speaker: str = "",
                   date_from: str = "", date_to: str = "", archived: int = 0, pinned: int = 0):
    u = require_user(request)
    from . import ai
    from .archive import archived_ids
    from .search import search_library
    arch = archived_ids(u["id"])
    mine = [e for (uid, _), e in INDEX.items() if uid == u["id"]]
    terms = [t for t in q.lower().split() if t]
    fts_hits = search_library(u["id"], q) if terms else {}
    out = []
    for e in mine:
        is_arch = e["id"] in arch
        # Like Gmail: archived recordings leave the list but still turn up in searches.
        if archived and not is_arch:
            continue
        if not archived and is_arch and not terms:
            continue
        if pinned and not e.get("pinned"):
            continue
        if terms:
            if fts_hits:
                if e["id"] not in fts_hits and not all(t in e["_search"] for t in terms):
                    continue
            elif not all(t in e["_search"] for t in terms):
                continue
        if tag and tag not in {t["name"] for t in e["tags"]}:
            continue
        if speaker and speaker not in e["speakers"]:
            continue
        day = (e["recording_at"] or "")[:10]
        if (date_from and day < date_from) or (date_to and day > date_to):
            continue
        item = {**public(e), "archived": is_arch}
        if fts_hits.get(e["id"]):
            item["snippet"] = fts_hits[e["id"]]
        out.append(item)
    if not terms and not archived:
        out.sort(key=lambda e: (1 if e.get("pinned") else 0, e["recording_at"] or ""), reverse=True)
    else:
        out.sort(key=lambda e: e["recording_at"] or "", reverse=True)
    tags = sorted({t["name"]: t for e in mine for t in e["tags"] if t["name"]}.values(),
                  key=lambda t: t["name"].lower())
    speakers = sorted({s for e in mine for s in e["speakers"]})
    with db() as c:
        in_trash = c.execute("SELECT COUNT(*) FROM tombstones WHERE user_id=? AND purged=0", (u["id"],)).fetchone()[0]
    return {"recordings": out, "tags": tags, "speakers": speakers, "total": len(mine), "trash": in_trash,
            "archived": len(arch & {e["id"] for e in mine}),
            "pinned": sum(1 for e in mine if e.get("pinned") and e["id"] not in arch),
            "gemini_available": bool(ai.gemini_api_key()),
            "transcription_available": ai.transcription_provider()[0] is not None,
            "pocket_connected": bool(u["pocket_api_key"])}


@app.put("/api/recordings/{rec_id}/title")
async def api_rename(request: Request, rec_id: str):
    """Rename a recording. An empty title goes back to the original (Pocket's, or the upload's)."""
    u = require_user(request)
    e = entry_or_404(u, rec_id)
    title = " ".join(str((await json_body(request)).get("title") or "").split())[:200]
    with db() as c:
        if title and title != e.get("original_title"):
            c.execute("INSERT INTO custom_titles (user_id, rec_id, title, updated_at) VALUES (?,?,?,?) "
                      "ON CONFLICT(user_id, rec_id) DO UPDATE SET title=excluded.title, updated_at=excluded.updated_at",
                      (u["id"], rec_id, title, datetime.now(timezone.utc).isoformat()))
        else:
            c.execute("DELETE FROM custom_titles WHERE user_id=? AND rec_id=?", (u["id"], rec_id))
    index_folder(u["id"], Path(e["_folder"]))
    n = INDEX[(u["id"], rec_id)]
    log.info("[%s] %s %s", u["username"], "renamed" if n["renamed"] else "reset the name of", rec_id)
    return {"title": n["title"], "original_title": n["original_title"], "renamed": n["renamed"]}


@app.get("/api/recordings/{rec_id}")
async def api_detail(request: Request, rec_id: str):
    u = require_user(request)
    e = entry_or_404(u, rec_id)
    folder = Path(e["_folder"])
    rec = json.loads((folder / "recording.json").read_text(encoding="utf-8"))
    read = lambda n: (folder / n).read_text(encoding="utf-8") if (folder / n).exists() else None
    state = get_state(u["id"], rec_id)
    from .archive import is_archived
    from .meta import get_note, is_pinned, local_tags
    cal = None
    if (folder / "calendar.json").exists():
        try:
            cal = json.loads((folder / "calendar.json").read_text(encoding="utf-8"))
        except Exception:
            cal = None
    return {**public(e), "archived": is_archived(u["id"], rec_id), "pinned": is_pinned(u["id"], rec_id),
            "note": get_note(u["id"], rec_id), "local_tags": local_tags(u["id"], rec_id), "calendar": cal,
            "segments": named_segments(rec, folder), "summary_md": read("summary.md"),
            "gemini_md": read("transcript.gemini.md"), "synced_at": state["synced_at"] if state else None}


@app.get("/api/recordings/{rec_id}/audio")
async def api_audio(request: Request, rec_id: str):
    u = require_user(request)
    audio = find_audio(Path(entry_or_404(u, rec_id)["_folder"]))
    if not audio:
        raise HTTPException(404, "no audio downloaded")
    return FileResponse(audio, media_type=mimetypes.guess_type(audio.name)[0] or "audio/mp4")


@app.post("/api/recordings/{rec_id}/sync")
async def api_resync(request: Request, rec_id: str):
    u = require_user(request)
    if entry_or_404(u, rec_id).get("source") == "upload":
        raise HTTPException(400, "Uploaded recordings aren't in Pocket, so there's nothing to re-sync.")
    try:
        await sync_recording(u, rec_id, force=True)
    except PocketAuthError as e:
        raise HTTPException(400, str(e))
    return public(entry_or_404(u, rec_id))


@app.post("/api/recordings/{rec_id}/gemini")
async def api_gemini(request: Request, rec_id: str):
    u = require_user(request)
    from . import ai
    if not ai.gemini_api_key():
        raise HTTPException(400, "Gemini API key is not set (add it in Settings → AI or .env)")
    folder = Path(entry_or_404(u, rec_id)["_folder"])
    audio = find_audio(folder)
    if not audio:
        raise HTTPException(400, "no audio downloaded for this recording")
    rec = json.loads((folder / "recording.json").read_text(encoding="utf-8"))
    try:
        await run_gemini(rec, folder, audio)
    except Exception as ex:
        raise HTTPException(502, f"Gemini failed: {ex}")
    with db() as c:
        c.execute("UPDATE recordings SET gemini_done=1 WHERE user_id=? AND id=?", (u["id"], rec_id))
    index_folder(u["id"], folder)
    return {"ok": True}


@app.post("/api/sync")
async def api_sync_mine(request: Request):
    u = require_user(request)
    if not u["pocket_api_key"]:
        raise HTTPException(400, "Connect your Pocket account in Settings first")
    spawn(poll_user(u))
    return {"ok": True}


@app.post("/sync")
async def admin_sync_all(request: Request, full: bool = False):
    """Sync every connected user. Accepts an admin session or Authorization: Bearer $ADMIN_TOKEN."""
    auth_hdr = request.headers.get("Authorization") or ""
    if not (ADMIN_TOKEN and hmac.compare_digest(auth_hdr, f"Bearer {ADMIN_TOKEN}")):
        require_admin(request)

    async def run():
        for u in all_users():
            if u["pocket_api_key"]:
                await poll_user(u, full=full)
    spawn(run())
    return {"ok": True, "started": "full" if full else "last 7 days"}


# ---------------------------------------------------------------- feature routers
from . import connector as _connector, delivery as _delivery, features as _features, integrations as _integrations  # noqa: E402
from . import trash as _trash  # noqa: E402
from . import uploads as _uploads  # noqa: E402
from . import updates as _updates  # noqa: E402
from . import archive as _archive  # noqa: E402
from . import shares as _shares  # noqa: E402
from . import voices as _voices  # noqa: E402
from . import oauth as _oauth  # noqa: E402
from . import meta as _meta  # noqa: E402
from . import search as _search  # noqa: E402
from . import automations as _automations  # noqa: E402

app.include_router(_features.router)
app.include_router(_delivery.router)
app.include_router(_integrations.router)
app.include_router(_connector.router)
app.include_router(_trash.router)
app.include_router(_uploads.router)
app.include_router(_updates.router)
app.include_router(_archive.router)
app.include_router(_shares.router)
app.include_router(_voices.router)
app.include_router(_oauth.router)
app.include_router(_meta.router)
app.include_router(_search.router)
app.include_router(_automations.router)
app.add_middleware(_connector.MCPGate)  # /mcp → read-only MCP server for Claude


@app.get("/static/{name}")
async def static_file(name: str):
    if not re.fullmatch(r"[a-z0-9-]+\.(js|css)", name) or not (STATIC_DIR / name).is_file():
        raise HTTPException(404, "not found")
    return FileResponse(STATIC_DIR / name, headers={"Cache-Control": "no-cache"})


# ---------------------------------------------------------------- icons (keep last: catch-all path)
ICON_FILES = {"icon.svg", "favicon-32.png", "icon-192.png", "icon-512.png",
              "icon-maskable-512.png", "apple-touch-icon.png"}


@app.get("/sw.js")
async def service_worker():
    # Minimal service worker so Android installs Pocket Library as an app (needed for the share sheet).
    return FileResponse(STATIC_DIR / "sw.js", media_type="text/javascript",
                        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})


@app.get("/favicon.ico")
async def favicon():
    return FileResponse(STATIC_DIR / "favicon-32.png", media_type="image/png")


@app.get("/{name}")
async def icon(name: str):
    if name not in ICON_FILES:
        raise HTTPException(404, "not found")
    return FileResponse(STATIC_DIR / name, media_type=mimetypes.guess_type(name)[0],
                        headers={"Cache-Control": "public, max-age=86400"})
