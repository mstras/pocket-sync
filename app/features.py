"""Pro-style features: summary templates, speaker names, action items, Ask Pocket,
Deep Research, infographics, per-user settings, background jobs and automations."""
from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import re
import secrets
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from . import ai
from .main import (GEMINI_API_KEY, INDEX, db, entry_or_404, find_audio, get_user, index_folder, json_body,
                   log, public, require_admin, require_user, run_gemini, setting, spawn)
from .render import named_segments, segments, speaker_map, write_text
from .templates_builtin import BUILTIN

router = APIRouter()

# ---------------------------------------------------------------- tables & settings
def init_feature_tables():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS user_settings (user_id INTEGER, key TEXT, value TEXT, PRIMARY KEY (user_id, key));
        CREATE TABLE IF NOT EXISTS templates (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            name TEXT, category TEXT, instructions TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS chats (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, rec_id TEXT,
            title TEXT, created_at TEXT, updated_at TEXT);
        CREATE TABLE IF NOT EXISTS chat_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER,
            role TEXT, kind TEXT, content TEXT, sources TEXT, extra TEXT, created_at TEXT);
        CREATE TABLE IF NOT EXISTS processed (user_id INTEGER, rec_id TEXT, kind TEXT, at TEXT,
            PRIMARY KEY (user_id, rec_id, kind));
        CREATE TABLE IF NOT EXISTS highlights (user_id INTEGER, day TEXT, content TEXT, recordings TEXT,
            created_at TEXT, PRIMARY KEY (user_id, day));
        CREATE TABLE IF NOT EXISTS integrations (user_id INTEGER, provider TEXT, config TEXT, auto_send INTEGER DEFAULT 0,
            updated_at TEXT, PRIMARY KEY (user_id, provider));
        CREATE TABLE IF NOT EXISTS sent_items (user_id INTEGER, rec_id TEXT, provider TEXT, item_key TEXT,
            external_id TEXT, at TEXT, PRIMARY KEY (user_id, rec_id, provider, item_key));
        CREATE TABLE IF NOT EXISTS action_overrides (user_id INTEGER, rec_id TEXT, item_key TEXT,
            done INTEGER, text TEXT, owner TEXT, due TEXT, deleted INTEGER DEFAULT 0,
            source TEXT DEFAULT 'override', updated_at TEXT, PRIMARY KEY (user_id, rec_id, item_key));
        """)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def set_setting(key: str, value: str):
    with db() as c:
        c.execute("INSERT INTO settings VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


USER_DEFAULTS = {
    "email": "",
    "email_summaries": False,
    "highlights_enabled": False,
    "highlights_email": True,
    "highlights_hour": 18,
    "timezone": os.getenv("TZ") or "UTC",
    "auto_speakers": True,
    "auto_template": "",
    "auto_gemini": False,
    "email_template": "",
    "automations_since": "",
    "voice_id": True,         # recognise people by voice in new recordings
    "swipe_left": "delete",   # phone list: swipe a recording left / right to …
    "swipe_right": "archive",
    "vault_sync": False,
    "upload_titles": "auto",  # name uploads like Pocket: auto (always) | generic (only made-up file names) | file      # write YAML-frontmatter Markdown notes to OBSIDIAN_DIR / VAULT_DIR
}


def user_settings(uid: int) -> dict:
    out = dict(USER_DEFAULTS)
    with db() as c:
        for r in c.execute("SELECT key, value FROM user_settings WHERE user_id=?", (uid,)):
            try:
                out[r["key"]] = json.loads(r["value"])
            except Exception:
                pass
    return out


def save_user_settings(uid: int, values: dict):
    with db() as c:
        for k, v in values.items():
            if k in USER_DEFAULTS:
                c.execute("""INSERT INTO user_settings VALUES (?,?,?)
                    ON CONFLICT(user_id, key) DO UPDATE SET value=excluded.value""", (uid, k, json.dumps(v)))


def is_processed(uid: int, rec_id: str, kind: str) -> bool:
    with db() as c:
        return c.execute("SELECT 1 FROM processed WHERE user_id=? AND rec_id=? AND kind=?",
                         (uid, rec_id, kind)).fetchone() is not None


def mark_processed(uid: int, rec_id: str, kind: str):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO processed VALUES (?,?,?,?)", (uid, rec_id, kind, now_iso()))

# ---------------------------------------------------------------- background jobs
JOBS: dict[str, dict] = {}


def start_job(uid: int, kind: str, fn, *args) -> dict:
    """fn(job, *args) is an async function; whatever it returns becomes job["result"]."""
    jid = secrets.token_hex(8)
    job = {"id": jid, "user_id": uid, "kind": kind, "status": "running", "progress": "Starting…",
           "result": None, "error": None, "started": time.time()}
    JOBS[jid] = job

    async def run():
        ai.PROGRESS.set(lambda msg: job.__setitem__("progress", msg))
        try:
            job["result"] = await fn(job, *args)
            job["status"] = "done"
        except (ai.AIError, HTTPException) as e:
            job["status"], job["error"] = "error", getattr(e, "detail", None) or str(e)
        except Exception as e:  # noqa: BLE001
            log.exception("job %s (%s) failed", jid, kind)
            job["status"], job["error"] = "error", str(e)
        job["finished"] = time.time()
        for k in [k for k, j in JOBS.items() if j.get("finished") and time.time() - j["finished"] > 3600]:
            JOBS.pop(k, None)

    spawn(run())
    return {"job": jid}


@router.get("/api/jobs/{jid}")
async def api_job(request: Request, jid: str):
    u = require_user(request)
    job = JOBS.get(jid)
    if not job or job["user_id"] != u["id"]:
        raise HTTPException(404, "job not found")
    return {k: v for k, v in job.items() if k != "user_id"}

# ---------------------------------------------------------------- recording helpers
def load(u: dict, rec_id: str):
    e = entry_or_404(u, rec_id)
    folder = Path(e["_folder"])
    rec = json.loads((folder / "recording.json").read_text(encoding="utf-8"))
    return e, folder, rec, named_segments(rec, folder)


def ts(sec: float) -> str:
    sec = int(sec or 0)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}" if sec >= 3600 else f"{sec // 60}:{sec % 60:02d}"


def transcript_text(segs: list[dict]) -> str:
    lines, prev = [], None
    for s in segs:
        if s["speaker"] != prev:
            lines.append(f"\n[{ts(s['start'])}] {s['speaker']}: {s['text']}")
            prev = s["speaker"]
        else:
            lines.append(s["text"])
    return " ".join(lines).strip()


def header(e: dict) -> str:
    when = (e.get("recording_at") or "")[:16].replace("T", " ")
    return f"Recording: {e['title']}\nDate: {when}\nDuration: {round((e.get('duration') or 0) / 60)} min\n"


async def fit_transcript(feature: str, e: dict, segs: list[dict], job: dict | None = None) -> str:
    """Return transcript text that fits the model; long ones are condensed chunk by chunk first."""
    text = transcript_text(segs)
    limit = ai.context_chars(feature)
    if len(text) <= limit:
        return text
    chunk = max(4000, limit // 2)
    parts = [text[i:i + chunk] for i in range(0, len(text), chunk)]
    notes = []
    for i, part in enumerate(parts, 1):
        if job:
            job["progress"] = f"Reading a long recording ({i}/{len(parts)})…"
        notes.append(await ai.generate(feature, (
            "Write detailed, factual notes of this part of a transcript. Keep every name, number, date, "
            "decision, action item and notable quote, with the [timestamps]. No preamble.\n\n" + part)))
    return "Detailed notes of the recording, in order (the full transcript was too long to include):\n\n" + "\n\n".join(notes)

# ---------------------------------------------------------------- templates & summaries
SUMMARY_SYSTEM = (
    "You turn transcripts of audio recordings into useful written summaries.\n"
    "Rules: use only what is in the transcript; never invent names, numbers, dates or commitments. "
    "If something a section asks for isn't in the recording, leave that section out (or write 'Not discussed.' "
    "when the template needs it). Write in Markdown. Don't add a title, the app shows one. Use the speakers' names "
    "where known. Write in the transcript's language unless the template says otherwise."
)


def templates_for(uid: int) -> list[dict]:
    with db() as c:
        custom = [{"id": f"c{r['id']}", "name": r["name"], "category": r["category"] or "My templates",
                   "instructions": r["instructions"], "builtin": False}
                  for r in c.execute("SELECT * FROM templates WHERE user_id=? ORDER BY name", (uid,))]
    return custom + list(BUILTIN.values())


def template(uid: int, tid: str) -> dict:
    t = next((t for t in templates_for(uid) if t["id"] == tid), None)
    if not t:
        raise HTTPException(404, "template not found")
    return t


def summaries_meta(folder: Path) -> dict:
    try:
        return json.loads((folder / "summaries" / "index.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


async def run_template(uid: int, rec_id: str, tid: str, job: dict | None = None) -> dict:
    u = get_user(uid)
    e, folder, rec, segs = load(u, rec_id)
    if not segs:
        raise HTTPException(400, "This recording has no transcript yet")
    t = template(uid, tid)
    if job:
        job["progress"] = f"Writing “{t['name']}”…"
    text = await fit_transcript("summaries", e, segs, job)
    md = await ai.generate("summaries", f"Template: {t['name']}\nInstructions: {t['instructions']}\n\n"
                                        f"{header(e)}\nTranscript:\n{text}", SUMMARY_SYSTEM)
    out = folder / "summaries"
    out.mkdir(exist_ok=True)
    write_text(out / f"{tid}.md", md.strip() + "\n")
    meta = summaries_meta(folder)
    meta[tid] = {"name": t["name"], "created_at": now_iso(), "provider": ai.provider_for("summaries")}
    write_text(out / "index.json", json.dumps(meta, indent=2))
    index_folder(uid, folder)
    from .automations import fire_webhooks, sync_to_vault
    try:
        sync_to_vault(uid, rec_id)
    except Exception:
        pass
    spawn(fire_webhooks(uid, "summary.created", {"recording_id": rec_id, "title": e["title"], "template_id": tid,
                                                 "template_name": t["name"], "markdown": md.strip()}))
    return {"template_id": tid, "name": t["name"], "markdown": md.strip()}


@router.get("/api/templates")
async def api_templates(request: Request):
    u = require_user(request)
    return templates_for(u["id"])


def _template_body(body: dict) -> tuple[str, str, str]:
    name = (body.get("name") or "").strip()
    instr = (body.get("instructions") or "").strip()
    if not name or not instr:
        raise HTTPException(400, "A template needs a name and instructions")
    return name[:80], (body.get("category") or "My templates").strip()[:40], instr[:4000]


@router.post("/api/templates")
async def api_template_create(request: Request):
    u = require_user(request)
    name, cat, instr = _template_body(await json_body(request))
    with db() as c:
        cur = c.execute("INSERT INTO templates (user_id, name, category, instructions, created_at) VALUES (?,?,?,?,?)",
                        (u["id"], name, cat, instr, now_iso()))
    return template(u["id"], f"c{cur.lastrowid}")


@router.put("/api/templates/{tid}")
async def api_template_update(request: Request, tid: str):
    u = require_user(request)
    if not re.fullmatch(r"c\d+", tid):
        raise HTTPException(400, "Built-in templates can't be edited. Duplicate it as your own instead.")
    name, cat, instr = _template_body(await json_body(request))
    with db() as c:
        c.execute("UPDATE templates SET name=?, category=?, instructions=? WHERE id=? AND user_id=?",
                  (name, cat, instr, int(tid[1:]), u["id"]))
    return template(u["id"], tid)


@router.delete("/api/templates/{tid}")
async def api_template_delete(request: Request, tid: str):
    u = require_user(request)
    if re.fullmatch(r"c\d+", tid):
        with db() as c:
            c.execute("DELETE FROM templates WHERE id=? AND user_id=?", (int(tid[1:]), u["id"]))
    return {"ok": True}


@router.get("/api/recordings/{rec_id}/summaries")
async def api_summaries(request: Request, rec_id: str):
    u = require_user(request)
    folder = Path(entry_or_404(u, rec_id)["_folder"])
    meta = summaries_meta(folder)
    items = [{"template_id": tid, **m, "markdown": (folder / "summaries" / f"{tid}.md").read_text(encoding="utf-8")}
             for tid, m in meta.items() if (folder / "summaries" / f"{tid}.md").exists()]
    items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return {"pocket": (folder / "summary.md").read_text(encoding="utf-8") if (folder / "summary.md").exists() else None,
            "summaries": items, "ai_available": ai.available("summaries")}


@router.post("/api/recordings/{rec_id}/summaries")
async def api_summary_create(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    tid = (await json_body(request)).get("template_id") or "smart"
    template(u["id"], tid)
    return start_job(u["id"], "summary", lambda job: run_template(u["id"], rec_id, tid, job))


@router.delete("/api/recordings/{rec_id}/summaries/{tid}")
async def api_summary_delete(request: Request, rec_id: str, tid: str):
    u = require_user(request)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", tid):
        raise HTTPException(400, "invalid template id")
    folder = Path(entry_or_404(u, rec_id)["_folder"])
    sdir = (folder / "summaries").resolve()
    p = (sdir / f"{tid}.md").resolve()
    if not p.is_relative_to(sdir):
        raise HTTPException(400, "invalid template id")
    meta = summaries_meta(folder)
    meta.pop(tid, None)
    if sdir.is_dir():
        write_text(sdir / "index.json", json.dumps(meta, indent=2))
    if p.exists():
        p.unlink()
    index_folder(u["id"], folder)
    return {"ok": True}

# ---------------------------------------------------------------- speakers
def speaker_labels(rec: dict, folder: Path) -> list[dict]:
    raw = segments(rec)
    names = speaker_map(folder)
    by = defaultdict(list)
    for s in raw:
        by[s["label"]].append(s)
    out = []
    from .voices import read_meta
    meta = read_meta(folder)
    for label, segs in by.items():
        m = meta.get(label) or {}
        out.append({"label": label, "original": segs[0]["speaker"], "name": names.get(label) or "",
                    "source": (m.get("source") or ("ai" if names.get(label) else "")) if names.get(label) else "",
                    "score": m.get("score"),
                    "segments": len(segs), "seconds": round(sum(max(0, s["end"] - s["start"]) for s in segs)),
                    "sample": " ".join(s["text"] for s in segs[:3])[:200]})
    return sorted(out, key=lambda x: -x["seconds"])


def save_speakers(uid: int, folder: Path, mapping: dict):
    clean = {str(k): str(v).strip()[:60] for k, v in mapping.items() if str(v or "").strip()}
    write_text(folder / "speakers.json", json.dumps(clean, indent=2, ensure_ascii=False))
    index_folder(uid, folder)


@router.get("/api/recordings/{rec_id}/speakers")
async def api_speakers(request: Request, rec_id: str):
    u = require_user(request)
    _, folder, rec, _ = load(u, rec_id)
    from .voices import available as voice_ok, people
    return {"speakers": speaker_labels(rec, folder), "ai_available": ai.available("speakers"),
            "voice_available": voice_ok(), "people": [p["name"] for p in people(u["id"])]}


@router.put("/api/recordings/{rec_id}/speakers")
async def api_speakers_set(request: Request, rec_id: str):
    u = require_user(request)
    _, folder, rec, _ = load(u, rec_id)
    body = await json_body(request)
    changed = {k: v.strip() for k, v in body.items() if isinstance(v, str)}
    mapping = {**speaker_map(folder), **changed}
    save_speakers(u["id"], folder, {k: v for k, v in mapping.items() if v.strip()})
    # Remember the people you named, learn their voices; forget voices for names you cleared.
    from . import voices
    meta = voices.read_meta(folder)
    for label, name in changed.items():
        if not name:
            meta.pop(label, None)
            with db() as c:
                c.execute("DELETE FROM voiceprints WHERE user_id=? AND rec_id=? AND label=?", (u["id"], rec_id, label))
    voices.write_meta(folder, meta)
    named = {k: v for k, v in changed.items() if v}
    if named:
        spawn(voices.learn(u["id"], rec_id, named))
    return {"speakers": speaker_labels(rec, folder)}


async def run_speakers(uid: int, rec_id: str, job: dict | None = None) -> dict:
    u = get_user(uid)
    e, folder, rec, _ = load(u, rec_id)
    labels = speaker_labels(rec, folder)
    if not labels:
        raise HTTPException(400, "This recording has no transcript yet")
    raw = segments(rec)
    from . import voices
    meta = voices.read_meta(folder)
    mapping = dict(speaker_map(folder))
    yours = {l for l, m in meta.items() if (m or {}).get("source") == "you"}
    if not meta and mapping:
        yours = set(mapping)  # names set before voice recognition existed: treat them as yours
    found, by_voice = {}, {}
    # 1. Voices: compare each speaker with the people you've named before.
    if voices.available() and voices.user_voice_on(uid):
        if job:
            job["progress"] = "Listening for voices you know…"
        try:
            embs = await asyncio.to_thread(voices.recording_embeddings, folder, rec,
                                           [l["label"] for l in labels if l["label"] not in yours])
            taken = {voices.person_id(uid, mapping[l]) for l in yours if mapping.get(l)}
            for label, m in voices.match(uid, embs, taken).items():
                mapping[label] = m["name"]
                meta[label] = {"source": "voice", "score": m["score"]}
                found[label] = by_voice[label] = m["name"]
                with db() as c:
                    c.execute("UPDATE people SET last_heard=? WHERE id=?", (now_iso(), m["person_id"]))
        except Exception as ex:
            log.warning("voice matching failed for %s: %s", rec_id, ex)
    if by_voice:  # keep voice matches even if the AI step below fails
        save_speakers(uid, folder, mapping)
        voices.write_meta(folder, meta)
    if not ai.available("speakers") or len(by_voice) + len(yours) >= len(labels):
        save_speakers(uid, folder, mapping)
        voices.write_meta(folder, meta)
        return {"named": found, "speakers": speaker_labels(rec, folder)}
    if job:
        job["progress"] = "Working out who's speaking…"
    excerpt = transcript_text([{**s, "speaker": f"<{s['label']}>"} for s in raw])[:ai.context_chars("speakers") // 2]
    owner = (rec.get("recorded_by") or {}).get("display_name") or ""
    known = voices.hints(uid)
    from .automations import calendar_hints
    cal_hint = calendar_hints(folder)
    already = "\n".join(f"<{l}> is {n} (recognised by voice)" for l, n in by_voice.items())
    prompt = (
        (known + "\n\n" if known else "") + (cal_hint + "\n\n" if cal_hint else "") + (already + "\n\n" if already else "") +
        "Each speaker in this transcript is shown as <LABEL>. Work out each speaker's real name from the "
        "conversation: people addressing each other, introductions, sign-offs, context. "
        f"The person who made the recording is probably {owner!r} if that name fits.\n"
        "Return JSON: {\"speakers\": [{\"label\": \"A\", \"name\": \"Dana\" or null, \"confidence\": 0-1, "
        "\"evidence\": \"short quote\"}]}. Use null when you aren't reasonably sure; never guess a common name.\n\n"
        f"Labels: {', '.join(l['label'] for l in labels)}\n\n{excerpt}")
    data = await ai.generate_json("speakers", prompt)
    for s in (data.get("speakers") if isinstance(data, dict) else data) or []:
        if isinstance(s, dict) and s.get("name") and float(s.get("confidence") or 0) >= 0.6 and str(s.get("label")):
            label = str(s["label"])
            if label in yours or label in by_voice:  # never overwrite your names or voice matches
                continue
            mapping[label] = s["name"]
            meta[label] = {"source": "ai", "score": round(float(s.get("confidence") or 0), 2)}
            found[label] = s["name"]
    save_speakers(uid, folder, mapping)
    voices.write_meta(folder, meta)
    return {"named": found, "speakers": speaker_labels(rec, folder)}


@router.post("/api/recordings/{rec_id}/speakers/auto")
async def api_speakers_auto(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    return start_job(u["id"], "speakers", lambda job: run_speakers(u["id"], rec_id, job))

# ---------------------------------------------------------------- action items
def item_key(text: str) -> str:
    return hashlib.sha1(re.sub(r"\W+", " ", text.lower()).strip().encode()).hexdigest()[:12]


def action_items(folder: Path, rec: dict, uid: int | None = None, rec_id: str | None = None) -> list[dict]:
    items, seen = [], set()
    summ = rec.get("summarizations")
    groups = summ.values() if isinstance(summ, dict) else summ if isinstance(summ, list) else []
    for g in groups:
        if not isinstance(g, dict):
            continue
        for a in g.get("actionItems") or g.get("action_items") or []:
            text = (a.get("title") or a.get("text") or a.get("description") or "") if isinstance(a, dict) else str(a)
            if text.strip() and item_key(text) not in seen:
                seen.add(item_key(text))
                items.append({"key": item_key(text), "text": text.strip(), "source": "pocket",
                              "done": bool(isinstance(a, dict) and (a.get("completed") or a.get("isCompleted"))),
                              "owner": (a.get("assignee") or a.get("owner") or "") if isinstance(a, dict) else "",
                              "due": (a.get("due") or "") if isinstance(a, dict) else ""})
    try:
        extracted = json.loads((folder / "actions.json").read_text(encoding="utf-8"))
    except Exception:
        extracted = []
    for a in extracted:
        if a.get("text") and item_key(a["text"]) not in seen:
            seen.add(item_key(a["text"]))
            items.append({"key": item_key(a["text"]), "text": a["text"], "source": "ai", "done": False,
                          "owner": a.get("owner") or "", "due": a.get("due") or ""})
    rid = rec_id or rec.get("id")
    if uid is not None and rid:
        try:
            with db() as c:
                ov = {r["item_key"]: dict(r) for r in c.execute(
                    "SELECT * FROM action_overrides WHERE user_id=? AND rec_id=?", (uid, rid)
                ).fetchall()}
        except Exception:
            ov = {}
        if ov:
            merged = []
            for it in items:
                o = ov.pop(it["key"], None)
                if o:
                    if o.get("deleted"):
                        continue
                    if o.get("done") is not None:
                        it["done"] = bool(o["done"])
                    if o.get("text"):
                        it["text"] = o["text"]
                    if o.get("owner") is not None:
                        it["owner"] = o["owner"]
                    if o.get("due") is not None:
                        it["due"] = o["due"]
                merged.append(it)
            for k, o in ov.items():
                if not o.get("deleted") and o.get("source") == "user" and o.get("text"):
                    merged.append({"key": k, "text": o["text"], "source": "user", "done": bool(o.get("done")),
                                   "owner": o.get("owner") or "", "due": o.get("due") or ""})
            items = merged
    return items


async def run_extract_actions(uid: int, rec_id: str, job: dict | None = None) -> dict:
    u = get_user(uid)
    e, folder, rec, segs = load(u, rec_id)
    if not segs:
        raise HTTPException(400, "This recording has no transcript yet")
    if job:
        job["progress"] = "Finding action items…"
    text = await fit_transcript("actions", e, segs, job)
    data = await ai.generate_json("actions", (
        "List every concrete action item, task, follow-up or commitment in this transcript. "
        "Return JSON {\"items\": [{\"text\": \"imperative task\", \"owner\": \"name or empty\", "
        "\"due\": \"date/time as said, or empty\"}]}. Empty list if none.\n\n" + header(e) + text))
    items = [i for i in (data.get("items") if isinstance(data, dict) else data) or [] if isinstance(i, dict) and i.get("text")]
    write_text(folder / "actions.json", json.dumps(items, indent=2, ensure_ascii=False))
    return {"items": action_items(folder, rec, uid=uid, rec_id=rec_id)}


@router.get("/api/recordings/{rec_id}/actions")
async def api_actions(request: Request, rec_id: str):
    u = require_user(request)
    _, folder, rec, _ = load(u, rec_id)
    with db() as c:
        sent = defaultdict(list)
        for r in c.execute("SELECT provider, item_key FROM sent_items WHERE user_id=? AND rec_id=?", (u["id"], rec_id)):
            sent[r["item_key"]].append(r["provider"])
    items = action_items(folder, rec, uid=u["id"], rec_id=rec_id)
    for i in items:
        i["sent_to"] = sent.get(i["key"], [])
    return {"items": items, "ai_available": ai.available("actions"),
            "extracted": (folder / "actions.json").exists()}


@router.post("/api/recordings/{rec_id}/actions")
async def api_action_create(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    body = await json_body(request)
    text = " ".join(str(body.get("text") or "").split())[:500]
    if not text:
        raise HTTPException(400, "Enter a task description")
    owner = str(body.get("owner") or "").strip()[:80]
    due = str(body.get("due") or "").strip()[:80]
    key = "u_" + secrets.token_hex(5)
    with db() as c:
        c.execute(
            "INSERT INTO action_overrides (user_id, rec_id, item_key, done, text, owner, due, deleted, source, updated_at) "
            "VALUES (?,?,?,0,?,?,?,0,'user',?)",
            (u["id"], rec_id, key, text, owner, due, now_iso()),
        )
    return {"ok": True, "item": {"key": key, "text": text, "owner": owner, "due": due, "done": False, "source": "user", "sent_to": []}}


@router.patch("/api/recordings/{rec_id}/actions/{key}")
async def api_action_update(request: Request, rec_id: str, key: str):
    u = require_user(request)
    _, folder, rec, _ = load(u, rec_id)
    body = await json_body(request)
    existing = next((i for i in action_items(folder, rec, uid=u["id"], rec_id=rec_id) if i["key"] == key), None)
    if not existing:
        raise HTTPException(404, "action item not found")
    done = int(bool(body["done"])) if "done" in body else int(bool(existing["done"]))
    text = " ".join(str(body["text"]).split())[:500] if "text" in body and str(body["text"]).strip() else existing["text"]
    owner = str(body["owner"]).strip()[:80] if "owner" in body else (existing.get("owner") or "")
    due = str(body["due"]).strip()[:80] if "due" in body else (existing.get("due") or "")
    src = existing.get("source") if existing.get("source") == "user" else "override"
    with db() as c:
        c.execute(
            """INSERT INTO action_overrides (user_id, rec_id, item_key, done, text, owner, due, deleted, source, updated_at)
               VALUES (?,?,?,?,?,?,?,0,?,?)
               ON CONFLICT(user_id, rec_id, item_key) DO UPDATE SET
               done=excluded.done, text=excluded.text, owner=excluded.owner, due=excluded.due,
               deleted=0, updated_at=excluded.updated_at""",
            (u["id"], rec_id, key, done, text, owner, due, src, now_iso()),
        )
    return {"ok": True, "item": {**existing, "done": bool(done), "text": text, "owner": owner, "due": due}}


@router.delete("/api/recordings/{rec_id}/actions/{key}")
async def api_action_delete(request: Request, rec_id: str, key: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    with db() as c:
        row = c.execute("SELECT source FROM action_overrides WHERE user_id=? AND rec_id=? AND item_key=?",
                        (u["id"], rec_id, key)).fetchone()
        if row and row["source"] == "user":
            c.execute("DELETE FROM action_overrides WHERE user_id=? AND rec_id=? AND item_key=?",
                      (u["id"], rec_id, key))
        else:
            c.execute(
                """INSERT INTO action_overrides (user_id, rec_id, item_key, deleted, source, updated_at)
                   VALUES (?,?,?,1,'override',?)
                   ON CONFLICT(user_id, rec_id, item_key) DO UPDATE SET deleted=1, updated_at=excluded.updated_at""",
                (u["id"], rec_id, key, now_iso()),
            )
    return {"ok": True}


@router.get("/api/actions")
async def api_actions_all(request: Request, status: str = "open", owner: str = "", q: str = ""):
    """Cross-library Tasks view: all action items across the user's recordings."""
    u = require_user(request)
    with db() as c:
        sent_map: dict[tuple[str, str], list[str]] = defaultdict(list)
        for r in c.execute("SELECT rec_id, item_key, provider FROM sent_items WHERE user_id=?", (u["id"],)):
            sent_map[(r["rec_id"], r["item_key"])].append(r["provider"])
    mine = sorted([e for (uid, _), e in list(INDEX.items()) if uid == u["id"]],
                  key=lambda e: e.get("recording_at") or "", reverse=True)
    ql = q.strip().lower()
    ol = owner.strip().lower()
    items = []
    owners = set()
    open_count = done_count = 0
    for e in mine:
        folder = Path(e["_folder"])
        try:
            rec = json.loads((folder / "recording.json").read_text(encoding="utf-8"))
        except Exception:
            continue
        for it in action_items(folder, rec, uid=u["id"], rec_id=e["id"]):
            if it.get("owner"):
                owners.add(it["owner"])
            if it["done"]:
                done_count += 1
            else:
                open_count += 1
            if status == "open" and it["done"]:
                continue
            if status == "done" and not it["done"]:
                continue
            if ol and ol not in (it.get("owner") or "").lower():
                continue
            if ql and ql not in (it["text"] + " " + (it.get("owner") or "") + " " + e["title"]).lower():
                continue
            items.append({
                **it,
                "rec_id": e["id"],
                "recording_title": e["title"],
                "recording_at": e.get("recording_at"),
                "sent_to": sent_map.get((e["id"], it["key"]), []),
            })
    return {"items": items, "owners": sorted(owners), "open_count": open_count, "done_count": done_count}


@router.post("/api/recordings/{rec_id}/actions/extract")
async def api_actions_extract(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    return start_job(u["id"], "actions", lambda job: run_extract_actions(u["id"], rec_id, job))

# ---------------------------------------------------------------- retrieval (for Ask & Deep Research)
WORD = re.compile(r"[a-z0-9][a-z0-9'_-]*")
STOP = set("""a an and are as at be but by for from has have he her his i if in into is it its me my of on or our she
so that the their them then there these they this to was we were what when where which who will with you your
about did do does just like not up out can could would should been being also than too very how""".split())


def tokens(text: str) -> list[str]:
    return [w for w in WORD.findall(text.lower()) if w not in STOP and len(w) > 1]


_CORPUS: dict[int, tuple] = {}


def corpus(uid: int):
    """Chunks of every recording for this user, with BM25 statistics. Rebuilt when files change."""
    entries = [e for (u_, _), e in INDEX.items() if u_ == uid]
    sig = []
    for e in entries:
        f = Path(e["_folder"])
        try:
            sig.append((e["id"], (f / "recording.json").stat().st_mtime,
                        (f / "speakers.json").stat().st_mtime if (f / "speakers.json").exists() else 0))
        except FileNotFoundError:
            continue
    sig = tuple(sorted(sig))
    cached = _CORPUS.get(uid)
    if cached and cached[0] == sig:
        return cached[1]
    chunks = []
    for e in entries:
        f = Path(e["_folder"])
        try:
            rec = json.loads((f / "recording.json").read_text(encoding="utf-8"))
        except Exception:
            continue
        segs = named_segments(rec, f)
        meta = {"rec_id": e["id"], "title": e["title"], "date": (e.get("recording_at") or "")[:10]}
        summ = (f / "summary.md").read_text(encoding="utf-8") if (f / "summary.md").exists() else ""
        if summ.strip():
            chunks.append({**meta, "start": None, "text": summ[:3000]})
        buf, start, size = [], None, 0
        for s in segs:
            if start is None:
                start = s["start"]
            buf.append(f"{s['speaker']}: {s['text']}")
            size += len(s["text"])
            if size > 1100 or s["start"] - start > 120:
                chunks.append({**meta, "start": start, "text": " ".join(buf)})
                buf, start, size = [], None, 0
        if buf:
            chunks.append({**meta, "start": start, "text": " ".join(buf)})
    toks = [Counter(tokens(c["title"] + " " + c["text"])) for c in chunks]
    df = Counter()
    for t in toks:
        df.update(t.keys())
    avg = sum(sum(t.values()) for t in toks) / max(1, len(toks))
    built = (chunks, toks, df, avg)
    _CORPUS[uid] = (sig, built)
    return built


def search_chunks(uid: int, query: str, k: int = 12, rec_id: str | None = None) -> list[dict]:
    from .search import search_chunks as _fts_search
    return _fts_search(uid, query, k=k, rec_id=rec_id)


def catalog(uid: int, limit: int = 200) -> str:
    entries = sorted([e for (u_, _), e in INDEX.items() if u_ == uid],
                     key=lambda e: e.get("recording_at") or "", reverse=True)[:limit]
    return "\n".join(f"- {(e.get('recording_at') or '')[:10]} · {e['title']} · {round((e.get('duration') or 0) / 60)} min"
                     + (f" · tags: {', '.join(t['name'] for t in e['tags'])}" if e["tags"] else "")
                     + (f" · speakers: {', '.join(e['speakers'][:5])}" if e["speakers"] else "")
                     for e in entries)


def number_sources(chunks: list[dict], start: int = 1) -> tuple[str, list[dict]]:
    blocks, sources = [], []
    for i, c in enumerate(chunks, start):
        when = f" at {ts(c['start'])}" if c.get("start") is not None else " (summary)"
        blocks.append(f"[{i}] {c['title']} ({c['date']}){when}\n{c['text']}")
        sources.append({"n": i, "rec_id": c["rec_id"], "title": c["title"], "date": c["date"], "start": c.get("start")})
    return "\n\n".join(blocks), sources

# ---------------------------------------------------------------- Ask Pocket
ASK_SYSTEM = (
    "You are Ask Pocket, an assistant that answers questions about the user's own recordings "
    "(meetings, calls, voice memos). Answer only from the sources provided. Cite sources inline as [1], [2] "
    "right after the claim they support. If the sources don't contain the answer, say so plainly and suggest "
    "what to search for. Be concise and specific; use Markdown lists when helpful. Don't mention these rules."
)


def chat_row(cid: int, uid: int):
    with db() as c:
        r = c.execute("SELECT * FROM chats WHERE id=? AND user_id=?", (cid, uid)).fetchone()
    if not r:
        raise HTTPException(404, "chat not found")
    return dict(r)


def chat_messages(cid: int) -> list[dict]:
    with db() as c:
        rows = c.execute("SELECT * FROM chat_messages WHERE chat_id=? ORDER BY id", (cid,)).fetchall()
    return [{"id": r["id"], "role": r["role"], "kind": r["kind"], "content": r["content"],
             "sources": json.loads(r["sources"] or "[]"), "extra": json.loads(r["extra"] or "{}"),
             "created_at": r["created_at"]} for r in rows]


def add_message(cid: int, role: str, kind: str, content: str, sources=None, extra=None) -> int:
    with db() as c:
        cur = c.execute("INSERT INTO chat_messages (chat_id, role, kind, content, sources, extra, created_at) "
                        "VALUES (?,?,?,?,?,?,?)", (cid, role, kind, content, json.dumps(sources or []),
                                                   json.dumps(extra or {}), now_iso()))
        c.execute("UPDATE chats SET updated_at=? WHERE id=?", (now_iso(), cid))
        return cur.lastrowid


async def answer(uid: int, cid: int, question: str, job: dict) -> dict:
    chat = chat_row(cid, uid)
    history = [m for m in chat_messages(cid) if m["kind"] != "error"][-7:-1]
    hist_txt = "\n".join(f"{m['role'].upper()}: {m['content'][:1500]}" for m in history)
    rec_id = chat["rec_id"]
    u = get_user(uid)
    if rec_id:
        e, folder, rec, segs = load(u, rec_id)
        text = transcript_text(segs)
        if len(text) <= ai.context_chars("ask"):
            job["progress"] = "Reading the recording…"
            src_text = f"[1] {e['title']} ({(e.get('recording_at') or '')[:10]}), full transcript with [timestamps]:\n{text}"
            sources = [{"n": 1, "rec_id": rec_id, "title": e["title"], "date": (e.get("recording_at") or "")[:10], "start": None}]
            extra_rule = "Cite [1] and include the [m:ss] timestamp of the moment you rely on, e.g. [1 @ 12:30]."
        else:
            job["progress"] = "Searching the recording…"
            from .search import search_chunks_hybrid
            src_text, sources = number_sources(await search_chunks_hybrid(uid, question + " " + hist_txt[-300:], 16, rec_id))
            extra_rule = ""
        scope = f"The user is asking about one recording: {e['title']}."
    else:
        job["progress"] = "Searching your recordings…"
        k = 10 if ai.provider_for("ask") == "ollama" else 30
        from .search import search_chunks_hybrid
        src_text, sources = number_sources(await search_chunks_hybrid(uid, question + " " + hist_txt[-300:], k))
        scope = ("The user is asking across their whole library. Here is the list of their recordings, newest first "
                 "(use it for questions about what/when/how many):\n" + catalog(uid))
        extra_rule = ""
    job["progress"] = "Writing the answer…"
    prompt = (f"{scope}\n\n{('Conversation so far:' + chr(10) + hist_txt + chr(10) * 2) if hist_txt else ''}"
              f"Sources:\n{src_text or '(no matching passages found)'}\n\n{extra_rule}\nQuestion: {question}")
    reply = await ai.generate("ask", prompt, ASK_SYSTEM)
    used = {int(n) for n in re.findall(r"\[(\d+)(?:\s*@[^\]]*)?\]", reply)}
    mid = add_message(cid, "assistant", "answer", reply.strip(), [s for s in sources if s["n"] in used] or sources[:5])
    return {"message_id": mid}


async def deep_research(uid: int, cid: int, question: str, job: dict) -> dict:
    chat = chat_row(cid, uid)
    rec_filter = chat["rec_id"]
    job["progress"] = "Planning the research…"
    plan = await ai.generate_json("research", (
        "You are planning research across a person's own recordings to answer their question. "
        "Break it into 4-6 specific search questions that together cover it (who, what, when, decisions, numbers, "
        "changes over time, open issues). Return JSON {\"questions\": [\"...\"]}.\n\n"
        f"Their recordings:\n{catalog(uid, 150)}\n\nQuestion: {question}"))
    subqs = [q for q in (plan.get("questions") if isinstance(plan, dict) else plan) or [] if isinstance(q, str)][:6] or [question]
    gathered, seen = [], set()
    per = 5 if ai.provider_for("research") == "ollama" else 10
    from .search import search_chunks_hybrid
    for i, q in enumerate(subqs, 1):
        job["progress"] = f"Searching ({i}/{len(subqs)}): {q[:80]}"
        for c in await search_chunks_hybrid(uid, q + " " + question, per, rec_filter):
            key = (c["rec_id"], c.get("start"))
            if key not in seen:
                seen.add(key)
                gathered.append(c)
        await asyncio.sleep(0)
    gathered.sort(key=lambda c: (c["date"], c.get("start") or 0))
    src_text, sources = number_sources(gathered)
    limit = ai.context_chars("research")
    if len(src_text) > limit:
        src_text = src_text[:limit]
    job["progress"] = f"Writing the report from {len(gathered)} passages in {len({c['rec_id'] for c in gathered})} recordings…"
    report = await ai.generate("research", (
        "Write a research report answering the question from these passages of the user's recordings. "
        "Structure: a 2-3 sentence **Answer** first; then ## Findings with a ### subsection per theme; "
        "## Timeline (dated bullets) if things changed over time; ## People involved if relevant; "
        "## Open questions and gaps. Cite every claim with [n]. Note contradictions between recordings.\n\n"
        f"Research questions used: {json.dumps(subqs)}\n\nSources (chronological):\n{src_text}\n\nQuestion: {question}"),
        ASK_SYSTEM, temperature=0.3)
    used = {int(n) for n in re.findall(r"\[(\d+)\]", report)}
    mid = add_message(cid, "assistant", "research", report.strip(), [s for s in sources if s["n"] in used] or sources[:10],
                      {"questions": subqs, "passages": len(gathered)})
    return {"message_id": mid}


@router.get("/api/chats")
async def api_chats(request: Request, rec_id: str = ""):
    u = require_user(request)
    with db() as c:
        rows = c.execute("SELECT * FROM chats WHERE user_id=? AND (? = '' OR rec_id=?) ORDER BY updated_at DESC LIMIT 100",
                         (u["id"], rec_id, rec_id)).fetchall()
    return [dict(r) for r in rows]


@router.post("/api/chats")
async def api_chat_create(request: Request):
    u = require_user(request)
    body = await json_body(request)
    rec_id = body.get("rec_id") or None
    if rec_id:
        entry_or_404(u, rec_id)
    with db() as c:
        cur = c.execute("INSERT INTO chats (user_id, rec_id, title, created_at, updated_at) VALUES (?,?,?,?,?)",
                        (u["id"], rec_id, (body.get("title") or "New chat")[:120], now_iso(), now_iso()))
    return chat_row(cur.lastrowid, u["id"])


@router.get("/api/chats/{cid}")
async def api_chat(request: Request, cid: int):
    u = require_user(request)
    return {**chat_row(cid, u["id"]), "messages": chat_messages(cid), "ai_available": ai.available("ask")}


@router.delete("/api/chats/{cid}")
async def api_chat_delete(request: Request, cid: int):
    u = require_user(request)
    chat_row(cid, u["id"])
    with db() as c:
        c.execute("DELETE FROM chat_messages WHERE chat_id=?", (cid,))
        c.execute("DELETE FROM chats WHERE id=?", (cid,))
    return {"ok": True}


@router.post("/api/chats/{cid}/messages")
async def api_chat_send(request: Request, cid: int):
    u = require_user(request)
    chat = chat_row(cid, u["id"])
    body = await json_body(request)
    text = (body.get("content") or "").strip()
    mode = body.get("mode") or "ask"
    if not text:
        raise HTTPException(400, "Type a question first")
    feature = "research" if mode == "research" else "ask"
    if not ai.available(feature):
        raise HTTPException(400, "No AI is configured. An admin can set one up in Settings → AI.")
    add_message(cid, "user", mode, text)
    if chat["title"] in ("New chat", "", None):
        with db() as c:
            c.execute("UPDATE chats SET title=? WHERE id=?", (text[:80], cid))

    async def run(job):
        try:
            return await (deep_research if mode == "research" else answer)(u["id"], cid, text, job)
        except Exception as e:
            add_message(cid, "assistant", "error", f"Sorry, that didn't work: {getattr(e, 'detail', None) or e}")
            raise
    return start_job(u["id"], mode, run)

# ---------------------------------------------------------------- infographics
INFO_PROMPT = (
    "Design the content of a one-page infographic summarising this material. Return JSON with exactly these keys:\n"
    "{\"title\": \"short\", \"subtitle\": \"one line\", \"theme\": \"meeting|sales|finance|personal|learning|research|general\",\n"
    " \"stats\": [{\"value\": \"$2.4M\", \"label\": \"pipeline discussed\"}],   // 2-4 real numbers from the material only\n"
    " \"highlights\": [\"...\"],          // 3-5 key points, each under 18 words\n"
    " \"timeline\": [{\"time\": \"0:00 or a date\", \"label\": \"...\"}],  // 3-6 steps, or [] if not useful\n"
    " \"quote\": {\"text\": \"verbatim\", \"speaker\": \"name\"} or null,\n"
    " \"people\": [{\"name\": \"...\", \"role\": \"what they did here\"}],  // up to 5\n"
    " \"actions\": [\"...\"]}          // up to 5 next steps\n"
    "Use only facts from the material; leave a list empty rather than inventing.\n\n")


def clean_infographic(data) -> dict:
    d = data if isinstance(data, dict) else {}
    lst = lambda k, n: [x for x in (d.get(k) or []) if x][:n]
    return {"title": str(d.get("title") or "Summary")[:90], "subtitle": str(d.get("subtitle") or "")[:160],
            "theme": d.get("theme") or "general",
            "stats": [s for s in lst("stats", 4) if isinstance(s, dict) and s.get("value")],
            "highlights": [str(h) for h in lst("highlights", 5)],
            "timeline": [t for t in lst("timeline", 6) if isinstance(t, dict) and t.get("label")],
            "quote": d.get("quote") if isinstance(d.get("quote"), dict) and d["quote"].get("text") else None,
            "people": [p for p in lst("people", 5) if isinstance(p, dict) and p.get("name")],
            "actions": [str(a) for a in lst("actions", 5)], "created_at": now_iso()}


async def run_infographic(uid: int, rec_id: str, job: dict) -> dict:
    u = get_user(uid)
    e, folder, rec, segs = load(u, rec_id)
    if not segs:
        raise HTTPException(400, "This recording has no transcript yet")
    job["progress"] = "Designing the infographic…"
    text = await fit_transcript("infographics", e, segs, job)
    data = clean_infographic(await ai.generate_json("infographics", INFO_PROMPT + header(e) + text))
    data["source"] = {"rec_id": rec_id, "title": e["title"], "date": (e.get("recording_at") or "")[:10]}
    write_text(folder / "infographic.json", json.dumps(data, indent=2, ensure_ascii=False))
    index_folder(uid, folder)
    return data


@router.get("/api/recordings/{rec_id}/infographic")
async def api_infographic(request: Request, rec_id: str):
    u = require_user(request)
    folder = Path(entry_or_404(u, rec_id)["_folder"])
    p = folder / "infographic.json"
    return {"infographic": json.loads(p.read_text(encoding="utf-8")) if p.exists() else None,
            "ai_available": ai.available("infographics")}


@router.post("/api/recordings/{rec_id}/infographic")
async def api_infographic_make(request: Request, rec_id: str):
    u = require_user(request)
    entry_or_404(u, rec_id)
    return start_job(u["id"], "infographic", lambda job: run_infographic(u["id"], rec_id, job))


@router.post("/api/chats/{cid}/messages/{mid}/infographic")
async def api_chat_infographic(request: Request, cid: int, mid: int):
    u = require_user(request)
    chat_row(cid, u["id"])
    msg = next((m for m in chat_messages(cid) if m["id"] == mid), None)
    if not msg or msg["role"] != "assistant":
        raise HTTPException(404, "message not found")

    async def run(job):
        job["progress"] = "Designing the infographic…"
        data = clean_infographic(await ai.generate_json("infographics", INFO_PROMPT + msg["content"]))
        with db() as c:
            c.execute("UPDATE chat_messages SET extra=? WHERE id=?", (json.dumps({**msg["extra"], "infographic": data}), mid))
        return data
    return start_job(u["id"], "infographic", run)

# ---------------------------------------------------------------- settings
@router.get("/api/settings")
async def api_settings(request: Request):
    u = require_user(request)
    s = user_settings(u["id"])
    cfg = ai.config()
    from .automations import vault_dir
    return {**s, "ai": {f: ai.available(f) for f in ai.FEATURES},
            "gemini_transcription": bool(ai.gemini_api_key(cfg)),
            "transcription_provider": ai.transcription_provider(cfg)[0],
            "semantic_search": ai.semantic_enabled(),
            "vault_available": vault_dir() is not None,
            "smtp_configured": bool(json.loads(setting("smtp") or "{}").get("host")),
            "ai_provider": {f: ai.provider_for(f) for f in ai.FEATURES},
            "ai_models": {"gemini": cfg["gemini_model"], "openai": cfg["openai_model"],
                          "anthropic": cfg["anthropic_model"], "openai_compat": cfg["openai_compat_model"],
                          "ollama": cfg["ollama_model"]}}


@router.put("/api/settings")
async def api_settings_save(request: Request):
    u = require_user(request)
    body = await json_body(request)
    allowed = {k: body[k] for k in USER_DEFAULTS if k in body and k != "automations_since"}
    if "upload_titles" in allowed and allowed["upload_titles"] not in ("auto", "generic", "file"):
        raise HTTPException(400, "upload_titles must be auto, generic or file")
    for k in ("swipe_left", "swipe_right"):
        if k in allowed and allowed[k] not in ("archive", "delete", "none"):
            raise HTTPException(400, f"{k} must be archive, delete or none")
    if "highlights_hour" in allowed:
        allowed["highlights_hour"] = max(0, min(23, int(allowed["highlights_hour"])))
    if "timezone" in allowed:
        from zoneinfo import ZoneInfo
        try:
            ZoneInfo(allowed["timezone"])
        except Exception:
            raise HTTPException(400, f"Unknown time zone {allowed['timezone']!r}")
    if allowed.get("auto_template"):
        template(u["id"], allowed["auto_template"])
    if not user_settings(u["id"])["automations_since"]:
        allowed["automations_since"] = now_iso()
    save_user_settings(u["id"], allowed)
    return await api_settings(request)


@router.get("/api/admin/ai")
async def api_admin_ai(request: Request):
    require_admin(request)
    return ai.public_config()


@router.put("/api/admin/ai")
async def api_admin_ai_save(request: Request):
    require_admin(request)
    body = await json_body(request)
    cur = json.loads(setting("ai") or "{}")
    for k in ("provider", "gemini_model", "gemini_fallback_models", "openai_model", "openai_transcribe_model",
              "anthropic_model", "openai_compat_url", "openai_compat_model", "ollama_url", "ollama_model",
              "embedding_provider", "embedding_model"):
        if k in body:
            cur[k] = str(body[k] or "").strip()
    for secret_k in ("gemini_api_key", "openai_api_key", "anthropic_api_key", "openai_compat_api_key"):
        if secret_k in body:
            val = str(body[secret_k] or "").strip()
            if val and not val.startswith("••••"):
                cur[secret_k] = val
            elif body.get(f"clear_{secret_k}"):
                cur.pop(secret_k, None)
    for bk in ("fallback_to_ollama", "semantic_search"):
        if bk in body:
            cur[bk] = bool(body[bk])
    if isinstance(body.get("features"), dict):
        cur["features"] = {f: p for f, p in body["features"].items() if f in ai.FEATURES and p in ai.PROVIDERS}
    set_setting("ai", json.dumps(cur))
    return await api_admin_ai(request)


@router.post("/api/admin/ai/test")
async def api_admin_ai_test(request: Request):
    require_admin(request)
    prov = (await json_body(request)).get("provider") or "gemini"
    try:
        out = await ai.test(prov)
    except ai.AIError as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "reply": out.strip()[:200]}

# ---------------------------------------------------------------- automations after each sync
_auto_locks: dict[tuple, asyncio.Lock] = {}


async def post_sync(uid: int, rec_id: str):
    """Runs after every sync of a recording. Only acts on recordings made after the user's
    automations were set up, so connecting an account never floods AI calls or emails."""
    if len(_auto_locks) > 500:
        for k in [k for k, lk in list(_auto_locks.items()) if not lk.locked()]:
            _auto_locks.pop(k, None)
    lock = _auto_locks.setdefault((uid, rec_id), asyncio.Lock())
    async with lock:
        try:
            await _post_sync(uid, rec_id)
        except Exception:
            log.exception("[%s] automations failed for %s", uid, rec_id)


async def _post_sync(uid: int, rec_id: str):
    u = get_user(uid)
    e = INDEX.get((uid, rec_id))
    if not u or not e:
        return
    s = user_settings(uid)
    if not s["automations_since"]:
        save_user_settings(uid, {"automations_since": now_iso()})
        if e.get("source") != "upload":
            return
    # Uploads were sent on purpose just now, so they always get automations, however old the audio is.
    if e.get("source") != "upload" and (e.get("recording_at") or "") < s["automations_since"][:19]:
        return
    _, folder, rec, segs = load(u, rec_id)
    if not segs:
        return
    from .automations import fire_webhooks, match_calendar_for_recording, sync_to_vault
    if not is_processed(uid, rec_id, "calendar"):
        mark_processed(uid, rec_id, "calendar")
        try:
            await match_calendar_for_recording(uid, rec_id, apply_title=True)
        except Exception as ex:
            log.debug("[%s] calendar match failed for %s: %s", u["username"], rec_id, ex)
    from .voices import available as voice_ok
    if s["auto_speakers"] and (ai.available("speakers") or (voice_ok() and s.get("voice_id", True))) \
            and not is_processed(uid, rec_id, "speakers"):
        mark_processed(uid, rec_id, "speakers")
        try:
            await run_speakers(uid, rec_id)
        except Exception as ex:
            log.warning("[%s] auto speaker names failed for %s: %s", u["username"], rec_id, ex)
    if s["auto_gemini"] and ai.gemini_api_key() and e.get("source") != "upload" and not is_processed(uid, rec_id, "gemini"):
        audio = find_audio(folder)
        if audio:
            mark_processed(uid, rec_id, "gemini")
            try:
                await run_gemini(rec, folder, audio)
                index_folder(uid, folder)
            except Exception as ex:
                log.warning("[%s] auto Gemini transcript failed for %s: %s", u["username"], rec_id, ex)
    tid = s["auto_template"]
    if tid and ai.available("summaries") and not is_processed(uid, rec_id, f"tpl:{tid}"):
        mark_processed(uid, rec_id, f"tpl:{tid}")
        try:
            await run_template(uid, rec_id, tid)
        except Exception as ex:
            log.warning("[%s] auto summary failed for %s: %s", u["username"], rec_id, ex)
    from .search import embed_recording
    if ai.semantic_enabled() and not is_processed(uid, rec_id, "embed"):
        mark_processed(uid, rec_id, "embed")
        try:
            await embed_recording(uid, rec_id)
        except Exception as ex:
            log.debug("[%s] semantic embedding failed for %s: %s", u["username"], rec_id, ex)
    try:
        sync_to_vault(uid, rec_id)
    except Exception as ex:
        log.warning("[%s] vault sync failed for %s: %s", u["username"], rec_id, ex)
    from .integrations import auto_send
    await auto_send(uid, rec_id)
    from .delivery import maybe_email_summary
    await maybe_email_summary(uid, rec_id)
    if not is_processed(uid, rec_id, "webhook"):
        mark_processed(uid, rec_id, "webhook")
        cur_e = INDEX.get((uid, rec_id)) or e
        await fire_webhooks(uid, "recording.synced", {
            "recording_id": rec_id,
            "title": cur_e["title"],
            "recording_at": cur_e.get("recording_at"),
            "duration": cur_e.get("duration"),
            "speakers": cur_e.get("speakers") or [],
            "tags": [t["name"] for t in cur_e.get("tags") or [] if t.get("name")],
            "preview": cur_e.get("preview") or "",
        })
