"""Uploaded recordings: audio sent from a phone's share sheet (or the web app) instead of Pocket.

Uploads live next to Pocket recordings in the same folder layout, with ids starting `upl_` and
`"source": "upload"` in recording.json. They arrive without a transcript, so the server transcribes
them with Gemini automatically. The check is "has no transcript", not just "is an upload", so an
upload is never transcribed twice and Pocket recordings are never touched.

Auth for uploads: the web session, or an upload token (`psk_…`, scope "upload") for the iPhone
Shortcut. Upload tokens can't read the library, and connector tokens can't upload.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from .main import (INDEX, current_user, db, entry_or_404, get_user, index_folder, log, put_state,
                   rec_root, require_user, spawn, user_dir)
from .render import folder_for, render_transcript, transcribe_audio_sync, write_text

router = APIRouter()


class _HideTokens(logging.Filter):
    """Keep ?token=psk_… out of the access log."""
    def filter(self, record):
        if isinstance(record.args, tuple):
            record.args = tuple(re.sub(r"token=psk_[\w-]+", "token=***", a) if isinstance(a, str) else a
                                for a in record.args)
        return True


logging.getLogger("uvicorn.access").addFilter(_HideTokens())

UPLOAD_MAX_MB = int(os.getenv("UPLOAD_MAX_MB", "500"))
COMPRESS_UPLOADS = os.getenv("COMPRESS_UPLOADS", "false").strip().lower() in ("1", "true", "yes", "on")
PREFIX = "upl_"
# Formats Gemini accepts for audio understanding (m4a/mp4/webm go through as audio/mp4 and webm).
MIME = {".m4a": "audio/mp4", ".mp4": "audio/mp4", ".m4b": "audio/mp4", ".aac": "audio/aac", ".mp3": "audio/mpeg",
        ".wav": "audio/wav", ".ogg": "audio/ogg", ".oga": "audio/ogg", ".opus": "audio/ogg", ".flac": "audio/flac",
        ".aif": "audio/aiff", ".aiff": "audio/aiff", ".webm": "audio/webm", ".3gp": "audio/3gpp", ".amr": "audio/amr"}
BY_TYPE = {"audio/x-m4a": ".m4a", "audio/m4a": ".m4a", "audio/mp4": ".m4a", "video/mp4": ".mp4", "audio/mpeg": ".mp3",
           "audio/mp3": ".mp3", "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/wave": ".wav", "audio/ogg": ".ogg",
           "audio/opus": ".opus", "audio/flac": ".flac", "audio/x-flac": ".flac", "audio/aac": ".aac",
           "audio/webm": ".webm", "video/webm": ".webm", "audio/aiff": ".aiff", "audio/x-aiff": ".aiff",
           "audio/3gpp": ".3gp", "video/3gpp": ".3gp", "audio/amr": ".amr"}
TAG = {"name": "Uploaded", "color": "#7c6f64"}
_running: set[tuple] = set()


def is_upload(rec_id: str) -> bool:
    return rec_id.startswith(PREFIX)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()

# ---------------------------------------------------------------- auth
def upload_user(request: Request) -> dict:
    """Session (the web app / Android share target) or an upload token (iPhone Shortcut)."""
    from .connector import bearer, token_user
    # Header (Authorization: Bearer psk_…) or ?token=psk_… in the URL, so a Shortcut is one URL to paste.
    raw = (request.headers.get("authorization") or "").strip()
    tok = bearer(request.headers) or (raw if raw.startswith("psk_") else None) or request.query_params.get("token")
    if tok:
        u = token_user(tok, scope="upload")
        if not u:
            raise HTTPException(401, "This token can't upload. Create an upload token in Pocket Library → "
                                     "Settings → Share from your phone.")
        return u
    u = current_user(request)
    if not u:
        raise HTTPException(401, "not signed in")
    # Cross-site form posts can't set custom headers, so this blocks CSRF for cookie uploads.
    if request.headers.get("x-pocket-upload") != "1":
        raise HTTPException(400, "missing X-Pocket-Upload header")
    return u

# ---------------------------------------------------------------- helpers
def clean_title(name: str) -> str:
    stem = Path(name or "").stem
    stem = re.sub(r"[_]+", " ", stem).strip()
    return stem[:120] or "Uploaded recording"


GENERIC_WORDS = re.compile(r"\b(new|recording|recordings|rec|record|voice|memo|memos|audio|aud|ptt|whatsapp|wa|sound|"
                           r"track|file|untitled|note|notes|vn|at|am|pm)\b", re.I)


def generic_name(title: str) -> bool:
    """'New Recording 14', 'WhatsApp Ptt 2026-12-14 at 10.02.11', 'AUD-20261214-WA0003' → True."""
    return not GENERIC_WORDS.sub(" ", re.sub(r"[\d\W_]+", " ", title)).strip()


def duration_of(path: Path) -> float:
    try:
        import mutagen
        f = mutagen.File(str(path))
        return float(f.info.length) if f and f.info and f.info.length else 0.0
    except Exception:
        return 0.0


def parse_ts(t: str) -> float:
    parts = [int(p) for p in t.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    return parts[0] * 3600 + parts[1] * 60 + parts[2]


SPEAKER_LINE = re.compile(r"^\s*\*\*(.+?)\*\*\s*\[(\d{1,2}:\d{2}(?::\d{2})?)\]\s*(.*)$")


def segments_from_markdown(text: str, duration: float) -> list[dict]:
    """Turn Gemini's '**Speaker 1** [00:01:05]' paragraphs into Pocket-style transcript segments."""
    segs: list[dict] = []
    for line in (text or "").splitlines():
        m = SPEAKER_LINE.match(line)
        if m:
            segs.append({"speaker": m.group(1).strip(), "start": float(parse_ts(m.group(2))), "text": m.group(3).strip()})
        elif line.strip() and not line.startswith("#"):
            if not segs:
                segs.append({"speaker": "Speaker 1", "start": 0.0, "text": ""})
            segs[-1]["text"] = (segs[-1]["text"] + " " + line.strip()).strip()
    segs = [s for s in segs if s["text"]]
    for i, s in enumerate(segs):
        nxt = segs[i + 1]["start"] if i + 1 < len(segs) else max(duration, s["start"] + 5)
        s["end"] = max(nxt, s["start"])
    return segs


def read_rec(folder: Path) -> dict:
    return json.loads((folder / "recording.json").read_text(encoding="utf-8"))


def save_rec(folder: Path, rec: dict):
    write_text(folder / "recording.json", json.dumps(rec, indent=2, ensure_ascii=False))


def set_status(uid: int, folder: Path, **status):
    rec = read_rec(folder)
    rec["transcription"] = {**(rec.get("transcription") or {}), **status, "updated_at": now()}
    save_rec(folder, rec)
    index_folder(uid, folder)

def compress_audio_sync(src: Path) -> Path:
    """Optionally transcode large/uncompressed uploads (.wav/.aiff or any file when COMPRESS_UPLOADS=true) to Opus .ogg."""
    ext = src.suffix.lower()
    should = COMPRESS_UPLOADS or (ext in (".wav", ".aif", ".aiff") and src.stat().st_size > 10 * 1024 * 1024)
    if not should or ext in (".ogg", ".opus", ".m4a", ".mp3"):
        return src
    dest = src.with_suffix(".ogg")
    tmp = dest.with_suffix(".ogg.part")
    try:
        import av
        with av.open(str(src)) as inp, av.open(str(tmp), mode="w", format="ogg") as out:
            in_stream = next((s for s in inp.streams if s.type == "audio"), None)
            if not in_stream:
                return src
            out_stream = out.add_stream("libopus", rate=48000)
            out_stream.bit_rate = 64000
            resampler = av.AudioResampler(format="flt", layout="mono", rate=48000)
            for frame in inp.decode(in_stream):
                for rf in resampler.resample(frame):
                    for pkt in out_stream.encode(rf):
                        out.mux(pkt)
            for pkt in out_stream.encode(None):
                out.mux(pkt)
        if tmp.exists() and tmp.stat().st_size > 0 and tmp.stat().st_size < src.stat().st_size:
            tmp.replace(dest)
            if src != dest:
                src.unlink(missing_ok=True)
            log.info("compressed %s -> %s (%.1f MB)", src.name, dest.name, dest.stat().st_size / 1e6)
            return dest
        tmp.unlink(missing_ok=True)
    except Exception as ex:
        log.debug("audio compression skipped for %s: %s", src.name, ex)
        tmp.unlink(missing_ok=True)
    return src


# ---------------------------------------------------------------- transcription
async def transcribe(uid: int, rec_id: str, force: bool = False):
    """Transcribe an upload with the configured transcription provider (Gemini or OpenAI), then run automations."""
    key = (uid, rec_id)
    if key in _running:
        return
    e = INDEX.get(key)
    if not e or not is_upload(rec_id):
        return
    folder = Path(e["_folder"])
    rec = read_rec(folder)
    if ((rec.get("transcript") or {}).get("segments")) and not force:
        return  # already has a transcript: never transcribe twice
    from . import ai
    prov, cfg = ai.transcription_provider()
    if not prov:
        set_status(uid, folder, status="failed", error="Transcribing uploads needs Gemini or OpenAI. An admin can add an "
                                                         "API key in Settings → AI or .env.")
        return
    audio = next((p for p in folder.glob("audio.*") if not p.name.endswith((".part", ".tmp"))), None)
    if not audio:
        set_status(uid, folder, status="failed", error="The audio file is missing.")
        return
    _running.add(key)
    try:
        set_status(uid, folder, status="running", error=None)
        text = await asyncio.to_thread(transcribe_audio_sync, audio, prov, cfg, MIME.get(audio.suffix.lower()))
        rec = read_rec(folder)
        segs = segments_from_markdown(text, float(rec.get("duration") or 0))
        if not segs:
            raise RuntimeError("Transcription returned no speech (is there audio in the recording?)")
        if not rec.get("duration"):
            rec["duration"] = int(segs[-1]["end"])
        model_used = cfg["gemini_model"] if prov == "gemini" else (cfg.get("openai_transcribe_model") or "whisper-1")
        rec["transcript"] = {"segments": segs, "source": prov, "model": model_used}
        rec["transcription"] = {"status": "done", "error": None, "updated_at": now()}
        save_rec(folder, rec)
        write_text(folder / "transcript.md", render_transcript(rec))
        if rec.get("title_auto") and ai.available("summaries"):
            try:
                title = await ai.generate("summaries", "Write a short, specific title (max 8 words, no quotes, no "
                                          "date) for this recording based on its transcript:\n\n" + text[:6000])
                title = re.sub(r"[*_#`\"]+", "", (title or "").strip().splitlines()[0]).strip(" .'")
                title = " ".join(title.split()[:10])[:90]
                if title:
                    rec["title"], rec["title_auto"] = title, False
                    save_rec(folder, rec)
                    new = folder_for(folder.parent.parent, rec)
                    if new != folder and not new.exists():
                        new.parent.mkdir(parents=True, exist_ok=True)
                        shutil.move(str(folder), str(new))
                        folder = new
            except Exception as ex:
                log.info("upload %s: AI title skipped: %s", rec_id, ex)
        put_state(uid, rec_id, rec.get("updated_at") or now(), str(folder), True, True)
        index_folder(uid, folder)
        log.info("upload %s transcribed (%s segments)", rec_id, len(segs))
        from .features import post_sync
        await post_sync(uid, rec_id)
    except Exception as ex:
        log.warning("upload %s: transcription failed: %s", rec_id, ex)
        from .ai import GeminiBusy, retryable
        msg = str(ex)
        if retryable(ex) and not isinstance(ex, GeminiBusy):
            msg = "Gemini is busy right now and didn't answer after several tries. Try again in a few minutes."
        if folder.exists():
            set_status(uid, folder, status="failed", error=msg[:400])
    finally:
        _running.discard(key)


def resume_pending():
    """On start-up, pick up uploads that were waiting or mid-transcription when the server stopped."""
    for (uid, rec_id), e in list(INDEX.items()):
        if is_upload(rec_id) and e.get("transcription") in ("pending", "running"):
            spawn(transcribe(uid, rec_id))

# ---------------------------------------------------------------- endpoints
async def drain(request: Request):
    """Read and discard the body before answering with an error. Otherwise the phone is still sending the file
    when the server replies and closes the connection, and iOS shows "connection lost" instead of the reason."""
    limit, n = (UPLOAD_MAX_MB + 1) * 1024 * 1024, 0
    try:
        async for chunk in request.stream():
            n += len(chunk)
            if n > limit:
                break
    except Exception:
        pass


def _error(status: int, msg: str):
    # "message" is what the iPhone Shortcut shows in its notification; "detail" is what the web app reads.
    return JSONResponse({"ok": False, "detail": msg, "message": f"Not uploaded: {msg}"}, status_code=status)


@router.post("/api/upload")
async def api_upload(request: Request):
    try:
        u = upload_user(request)
    except HTTPException as ex:
        log.info("upload refused from %s: %s", request.client.host if request.client else "?", ex.detail)
        await drain(request)
        return _error(ex.status_code, str(ex.detail))
    try:
        return await save_upload(u, await request.form(), request)
    except HTTPException as ex:
        return _error(ex.status_code, str(ex.detail))


@router.get("/api/upload")
async def api_upload_get():
    return _error(405, "the Shortcut's Get Contents of URL must use Method POST, Request Body Form, "
                       "and a File field named 'file' set to Shortcut Input.")


@router.post("/share-target")
async def share_target(request: Request):
    """Android: Pocket Library installed from Chrome appears in the share sheet and posts here."""
    u = current_user(request)
    site = request.headers.get("sec-fetch-site", "none")
    if not u:
        return _page("Sign in first", "Open Pocket Library, sign in, then share the recording again.", "/login")
    if site not in ("none", "same-origin"):
        raise HTTPException(403, "cross-site upload refused")
    try:
        r = await save_upload(u, await request.form(), request)
    except HTTPException as ex:
        return _page("Couldn't upload that", str(ex.detail), "/")
    return RedirectResponse(f"/#{r['id']}", status_code=303)


def _page(title: str, msg: str, href: str):
    from html import escape
    return HTMLResponse(f"""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1">
<title>{escape(title)}</title><body style="font:16px system-ui;margin:0;display:grid;place-items:center;min-height:100vh;
background:#f4f1ea;color:#1f1b16"><div style="max-width:340px;padding:24px"><h2 style="font-weight:600">{escape(title)}</h2>
<p>{escape(msg)}</p><p><a href="{escape(href)}" style="color:#c2410c">Open Pocket Library</a></p></div>""", status_code=400)


async def save_upload(u: dict, form, request: Request) -> dict:
    f = form.get("file") or next((v for v in form.values() if hasattr(v, "filename")), None)
    if not isinstance(f, UploadFile) and not hasattr(f, "filename"):
        raise HTTPException(400, "no recording was sent. In the Shortcut, set Request Body to Form and add a "
                                 "File field named 'file' set to Shortcut Input, and run it from the Share menu.")
    name = f.filename or "recording"
    ext = Path(name).suffix.lower()
    if ext not in MIME:
        ext = BY_TYPE.get((f.content_type or "").split(";")[0].lower(), "")
    if ext not in MIME:
        raise HTTPException(415, f"Unsupported file type ({Path(name).suffix or f.content_type}). Send m4a, mp3, wav, "
                                 "ogg, opus, flac, aac or webm audio.")
    rec_id = PREFIX + secrets.token_hex(6)
    title = (str(form.get("title") or "").strip()[:120]) or None
    recorded = str(form.get("recorded_at") or "").strip()
    try:
        recorded = datetime.fromisoformat(recorded.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat() \
            if recorded else now()
    except ValueError:
        recorded = now()
    rec = {"id": rec_id, "source": "upload", "title": title or clean_title(name),
           "title_auto": not title and generic_name(clean_title(name)),
           "original_filename": name, "recording_at": recorded, "created_at": now(), "updated_at": now(),
           "duration": 0, "language": None, "tags": [TAG], "transcript": {"segments": []}, "summarizations": None,
           "transcription": {"status": "pending", "error": None, "updated_at": now()}}
    folder = folder_for(rec_root(u), rec)
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"audio{ext}"
    size, limit, sha = 0, UPLOAD_MAX_MB * 1024 * 1024, hashlib.sha256()
    try:
        with open(dest, "wb") as out:
            while chunk := await f.read(1 << 20):
                size += len(chunk)
                sha.update(chunk)
                if size > limit:
                    raise HTTPException(413, f"File is larger than {UPLOAD_MAX_MB} MB (UPLOAD_MAX_MB).")
                out.write(chunk)
        if size == 0:
            raise HTTPException(400, "The file is empty.")
    except HTTPException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    digest = sha.hexdigest()
    dup = next((e for (uid, _), e in INDEX.items() if uid == u["id"] and e.get("_sha256") == digest), None)
    if dup:  # the same file shared twice: keep the first copy
        shutil.rmtree(folder, ignore_errors=True)
        return {"ok": True, "id": dup["id"], "title": dup["title"], "duplicate": True,
                "status": dup.get("transcription") or "done", "message": f"Already uploaded as “{dup['title']}”."}
    rec["sha256"] = digest
    dest = await asyncio.to_thread(compress_audio_sync, dest)
    rec["duration"] = int(duration_of(dest))
    save_rec(folder, rec)
    put_state(u["id"], rec_id, rec["updated_at"], str(folder), True, False)
    index_folder(u["id"], folder)
    log.info("[%s] uploaded %s (%s, %.1f MB) as %s", u["username"], name, ext, size / 1e6, rec_id)
    spawn(transcribe(u["id"], rec_id))
    from .delivery import public_url
    base = public_url() or str(request.base_url).rstrip("/")
    return {"ok": True, "id": rec_id, "title": rec["title"], "status": "pending", "url": f"{base}/#{rec_id}",
            "message": f"Uploaded “{rec['title']}”. It'll be transcribed in a minute or two."}


@router.post("/api/recordings/{rec_id}/transcribe")
async def api_transcribe(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    if not is_upload(rec_id):
        raise HTTPException(400, "Only uploaded recordings are transcribed here. Pocket recordings already have "
                                 "Pocket's transcript; use Gemini transcript for a second one.")
    from . import ai
    if not ai.transcription_provider()[0]:
        raise HTTPException(400, "Transcribing uploads needs Gemini or OpenAI. An admin can add an API key in Settings → AI.")
    folder = Path(entry_or_404(u, rec_id)["_folder"])
    set_status(u["id"], folder, status="pending", error=None)
    spawn(transcribe(u["id"], rec_id, force=True))
    return {"ok": True, "status": "pending"}
