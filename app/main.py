"""pocket-sync: mirror Pocket AI recordings (audio, transcript, summaries) to local disk.

Triggers:
  * Pocket webhooks (POST /webhook, HMAC-verified)  -> near-instant sync
  * Periodic poll of /public/recordings              -> backfill + safety net

Optional:
  * Gemini re-transcription (TRANSCRIBE_WITH=gemini)
  * Copy audio into an inbox folder (e.g. a Speakr auto-process folder)
"""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import mimetypes
import os
import re
import shutil
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request

# ---------------------------------------------------------------- config
API_BASE = os.getenv("POCKET_API_BASE", "https://public.heypocketai.com/api/v1").rstrip("/")
API_KEY = os.environ.get("POCKET_API_KEY", "")
WEBHOOK_SECRET = os.getenv("POCKET_WEBHOOK_SECRET", "")
ALLOW_UNSIGNED = os.getenv("ALLOW_UNSIGNED_WEBHOOKS", "false").lower() == "true"
DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
POLL_MINUTES = int(os.getenv("POLL_INTERVAL_MINUTES", "30"))
BACKFILL_DAYS = int(os.getenv("BACKFILL_DAYS", "3650"))
DOWNLOAD_AUDIO = os.getenv("DOWNLOAD_AUDIO", "true").lower() == "true"
TRANSCRIBE_WITH = os.getenv("TRANSCRIBE_WITH", "pocket").lower()  # pocket | gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
INBOX_DIR = os.getenv("INBOX_DIR", "")  # e.g. Speakr auto-process folder
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")
MAX_TS_SKEW_MS = 5 * 60 * 1000

RECORDINGS_DIR = DATA_DIR / "recordings"
DB_PATH = DATA_DIR / "state.db"

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("pocket-sync")

# ---------------------------------------------------------------- state
def db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""CREATE TABLE IF NOT EXISTS recordings (
        id TEXT PRIMARY KEY, updated_at TEXT, folder TEXT,
        has_audio INTEGER DEFAULT 0, gemini_done INTEGER DEFAULT 0,
        synced_at TEXT)""")
    conn.execute("CREATE TABLE IF NOT EXISTS deliveries (key TEXT PRIMARY KEY, at TEXT)")
    return conn


def get_state(rec_id: str):
    with db() as c:
        return c.execute("SELECT updated_at, folder, has_audio, gemini_done FROM recordings WHERE id=?",
                         (rec_id,)).fetchone()


def put_state(rec_id, updated_at, folder, has_audio, gemini_done):
    with db() as c:
        c.execute("""INSERT INTO recordings VALUES (?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET updated_at=excluded.updated_at, folder=excluded.folder,
            has_audio=excluded.has_audio, gemini_done=excluded.gemini_done, synced_at=excluded.synced_at""",
                  (rec_id, updated_at, folder, int(has_audio), int(gemini_done),
                   datetime.now(timezone.utc).isoformat()))


def seen_delivery(key: str) -> bool:
    with db() as c:
        try:
            c.execute("INSERT INTO deliveries VALUES (?,?)", (key, datetime.now(timezone.utc).isoformat()))
            return False
        except sqlite3.IntegrityError:
            return True

# ---------------------------------------------------------------- pocket api
client: httpx.AsyncClient | None = None


async def api_get(path: str, params: dict | None = None) -> dict:
    for attempt in range(5):
        r = await client.get(f"{API_BASE}{path}", params=params)
        if r.status_code == 429:
            wait = int(r.headers.get("Retry-After", 2 ** attempt * 5))
            log.warning("rate limited, sleeping %ss", wait)
            await asyncio.sleep(wait)
            continue
        r.raise_for_status()
        body = r.json()
        if not body.get("success", True):
            raise RuntimeError(f"{path}: {body.get('error_code')} {body.get('error')}")
        return body
    raise RuntimeError(f"{path}: rate limited too many times")


async def list_all_recordings(start_date: str | None = None):
    page = 1
    while True:
        params = {"page": page, "limit": 100}
        if start_date:
            params["start_date"] = start_date
        body = await api_get("/public/recordings", params)
        for rec in body.get("data") or []:
            yield rec
        if not (body.get("pagination") or {}).get("has_more"):
            break
        page += 1

# ---------------------------------------------------------------- rendering
def slug(s: str, n: int = 60) -> str:
    s = re.sub(r"[^\w\s-]", "", s or "").strip()
    return re.sub(r"[\s_]+", "-", s)[:n].strip("-") or "untitled"


def folder_for(rec: dict) -> Path:
    when = rec.get("recording_at") or rec.get("created_at") or ""
    date = when[:10] if len(when) >= 10 else "unknown-date"
    return RECORDINGS_DIR / date[:4] / f"{date}_{slug(rec.get('title'))}_{rec['id'][:8]}"


def fmt_ts(sec: float) -> str:
    sec = int(sec or 0)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def render_transcript(rec: dict) -> str | None:
    segs = ((rec.get("transcript") or {}).get("segments")) or []
    if not segs:
        return None
    # Units aren't documented; if timestamps run far past the duration, treat them as ms.
    dur = float(rec.get("duration") or 0)
    max_end = max(float(s.get("end") or 0) for s in segs)
    scale = 1000.0 if dur and max_end > dur * 10 else 1.0
    lines = [f"# {rec.get('title') or 'Untitled'}"]
    prev = None
    for s in segs:
        who = s.get("speakerName") or s.get("speaker") or "Speaker"
        text = (s.get("text") or "").strip()
        if not text:
            continue
        if who != prev:
            lines += ["", f"**{who}** [{fmt_ts(float(s.get('start') or 0) / scale)}]"]
            prev = who
        lines.append(text)
    return "\n".join(lines).strip() + "\n"


def render_summaries(rec: dict) -> str | None:
    summ = rec.get("summarizations")
    if not summ:
        return None
    items = summ.values() if isinstance(summ, dict) else summ if isinstance(summ, list) else [summ]
    out = [f"# {rec.get('title') or 'Untitled'} — summary", ""]
    for item in items:
        if isinstance(item, str):
            out += [item, ""]
            continue
        if not isinstance(item, dict):
            continue
        for key in ("summary", "markdown", "content", "text"):
            val = item.get(key)
            if isinstance(val, str) and val.strip():
                out += [val.strip(), ""]
                break
            if isinstance(val, dict):
                txt = val.get("markdown") or val.get("content") or val.get("text")
                if isinstance(txt, str):
                    out += [txt.strip(), ""]
                    break
        actions = item.get("actionItems") or item.get("action_items")
        if isinstance(actions, list) and actions:
            out.append("## Action items")
            for a in actions:
                if isinstance(a, dict):
                    label = a.get("title") or a.get("text") or a.get("description") or json.dumps(a)
                    done = a.get("completed") or a.get("isCompleted")
                    out.append(f"- [{'x' if done else ' '}] {label}")
                else:
                    out.append(f"- [ ] {a}")
            out.append("")
    text = "\n".join(out).strip()
    return text + "\n" if len(out) > 2 else None


def write_text(path: Path, content: str | None):
    if content is None:
        return
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)

# ---------------------------------------------------------------- audio
async def download_audio(rec_id: str, folder: Path) -> Path | None:
    body = await api_get(f"/public/recordings/{rec_id}/audio-url", {"expires_in": 3600})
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


def find_audio(folder: Path) -> Path | None:
    return next((p for p in folder.glob("audio.*") if not p.name.endswith((".part", ".tmp"))), None)

# ---------------------------------------------------------------- gemini
GEMINI_PROMPT = (
    "Transcribe this audio recording verbatim in its original language. "
    "Identify distinct speakers as Speaker 1, Speaker 2, etc. (use real names only if they are "
    "clearly stated in the audio). Start a new paragraph at every speaker change, formatted as:\n"
    "**Speaker N** [HH:MM:SS]\n<text>\n\n"
    "Do not summarize, translate, or add commentary. Mark unintelligible parts as [inaudible]."
)


def gemini_transcribe_sync(audio: Path) -> str:
    from google import genai

    g = genai.Client(api_key=GEMINI_API_KEY)
    f = g.files.upload(file=str(audio))
    try:
        for _ in range(120):
            if getattr(f.state, "name", str(f.state)) != "PROCESSING":
                break
            time.sleep(5)
            f = g.files.get(name=f.name)
        resp = g.models.generate_content(model=GEMINI_MODEL, contents=[GEMINI_PROMPT, f])
        return (resp.text or "").strip() + "\n"
    finally:
        try:
            g.files.delete(name=f.name)
        except Exception:
            pass

# ---------------------------------------------------------------- sync
locks: dict[str, asyncio.Lock] = {}


async def sync_recording(rec_id: str, force: bool = False, listed: dict | None = None):
    lock = locks.setdefault(rec_id, asyncio.Lock())
    async with lock:
        state = get_state(rec_id)
        if listed and state and not force and state[0] == listed.get("updated_at") \
                and (state[2] or not DOWNLOAD_AUDIO):
            return  # unchanged since last sync
        rec = (await api_get(f"/public/recordings/{rec_id}",
                             {"include_transcript": "true", "include_summarizations": "true"}))["data"]
        folder = folder_for(rec)
        if state and state[1] and Path(state[1]) != folder and Path(state[1]).exists():
            shutil.move(state[1], folder)  # title changed -> rename folder
        folder.mkdir(parents=True, exist_ok=True)

        write_text(folder / "recording.json", json.dumps(rec, indent=2, ensure_ascii=False))
        write_text(folder / "transcript.md", render_transcript(rec))
        write_text(folder / "summary.md", render_summaries(rec))

        audio = find_audio(folder)
        if DOWNLOAD_AUDIO and not audio:
            try:
                audio = await download_audio(rec_id, folder)
                if audio and INBOX_DIR:
                    Path(INBOX_DIR).mkdir(parents=True, exist_ok=True)
                    shutil.copy2(audio, Path(INBOX_DIR) / f"{folder.name}{audio.suffix}")
            except Exception as e:
                log.warning("%s: audio download failed: %s", rec_id, e)

        gemini_done = bool(state and state[3])
        if TRANSCRIBE_WITH == "gemini" and audio and not gemini_done and GEMINI_API_KEY:
            try:
                log.info("%s: transcribing with %s", rec_id, GEMINI_MODEL)
                text = await asyncio.to_thread(gemini_transcribe_sync, audio)
                write_text(folder / "transcript.gemini.md", f"# {rec.get('title') or 'Untitled'}\n\n{text}")
                gemini_done = True
            except Exception as e:
                log.warning("%s: gemini transcription failed: %s", rec_id, e)

        put_state(rec_id, rec.get("updated_at"), str(folder), bool(audio), gemini_done)
        log.info("synced %s -> %s", rec_id, folder.relative_to(DATA_DIR))


def remove_recording(rec_id: str):
    state = get_state(rec_id)
    if state and state[1] and Path(state[1]).exists():
        dest = DATA_DIR / "deleted" / Path(state[1]).name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(state[1], dest)  # keep a copy; never hard-delete
        log.info("%s deleted in Pocket; moved local copy to %s", rec_id, dest)
    with db() as c:
        c.execute("DELETE FROM recordings WHERE id=?", (rec_id,))


async def poll_once(full: bool = False):
    start = (datetime.now(timezone.utc) - timedelta(days=BACKFILL_DAYS if full else 7)).strftime("%Y-%m-%d")
    n = 0
    async for rec in list_all_recordings(start):
        try:
            await sync_recording(rec["id"], listed=rec)
            n += 1
        except Exception as e:
            log.error("%s: sync failed: %s", rec.get("id"), e)
    log.info("poll complete (%s recordings checked)", n)


async def poller():
    first = True
    while True:
        try:
            await poll_once(full=first)
            first = False
        except Exception as e:
            log.error("poll failed: %s", e)
        await asyncio.sleep(POLL_MINUTES * 60)

# ---------------------------------------------------------------- web
def verify_signature(raw: bytes, ts: str | None, sig: str | None) -> bool:
    if not sig or not ts:
        return ALLOW_UNSIGNED
    try:
        if abs(time.time() * 1000 - int(ts)) > MAX_TS_SKEW_MS:
            return False
    except ValueError:
        return False
    expected = hmac.new(WEBHOOK_SECRET.encode(), f"{ts}.".encode() + raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


@asynccontextmanager
async def lifespan(_: FastAPI):
    global client
    if not API_KEY:
        raise SystemExit("POCKET_API_KEY is required")
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    db().close()
    client = httpx.AsyncClient(timeout=60, headers={"Authorization": f"Bearer {API_KEY}"})
    task = asyncio.create_task(poller())
    yield
    task.cancel()
    await client.aclose()


app = FastAPI(title="pocket-sync", lifespan=lifespan)
background: set[asyncio.Task] = set()


def spawn(coro):
    t = asyncio.create_task(coro)
    background.add(t)
    t.add_done_callback(background.discard)


@app.post("/webhook")
async def webhook(request: Request):
    raw = await request.body()
    if WEBHOOK_SECRET or not ALLOW_UNSIGNED:
        if not verify_signature(raw, request.headers.get("X-HeyPocket-Timestamp"),
                                request.headers.get("X-HeyPocket-Signature")):
            raise HTTPException(401, "bad signature")
    payload = json.loads(raw or b"{}")
    event = payload.get("event", "")
    rec_id = (payload.get("recording") or {}).get("id")
    if not rec_id:
        return {"ok": True, "ignored": "no recording id"}
    if seen_delivery(hashlib.sha256(raw).hexdigest()):
        return {"ok": True, "duplicate": True}
    log.info("webhook %s for %s", event, rec_id)
    if event == "recording.deleted":
        remove_recording(rec_id)
    else:
        spawn(sync_recording(rec_id, force=True))  # respond fast; Pocket times out at 30s
    return {"ok": True}


def require_admin(request: Request):
    if ADMIN_TOKEN and request.headers.get("Authorization") != f"Bearer {ADMIN_TOKEN}":
        raise HTTPException(401, "admin token required")


@app.post("/sync")
async def manual_sync(request: Request, full: bool = False):
    require_admin(request)
    spawn(poll_once(full=full))
    return {"ok": True, "started": "full" if full else "last 7 days"}


@app.post("/sync/{rec_id}")
async def manual_sync_one(request: Request, rec_id: str):
    require_admin(request)
    await sync_recording(rec_id, force=True)
    return {"ok": True}


@app.get("/healthz")
async def healthz():
    with db() as c:
        n = c.execute("SELECT COUNT(*) FROM recordings").fetchone()[0]
    return {"ok": True, "recordings": n, "transcribe_with": TRANSCRIBE_WITH}
