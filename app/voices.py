"""People and voice recognition.

When you name a speaker, Pocket Library remembers the person (in your People list) and, if the recording has
audio, saves a voiceprint: a small numeric fingerprint of how they sound, computed on this server by a
speaker-recognition model (CAM++, ~30 MB, runs on CPU). New recordings are compared against saved
voiceprints, and the AI also gets your People list as hints, so people are named even when nobody says
their name.

Nothing leaves the server. Deleting a person deletes their voiceprints; deleting a recording for good deletes
voiceprints learned from it.
"""
from __future__ import annotations

import asyncio
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request

from .main import INDEX, db, find_audio, json_body, log, require_user

router = APIRouter()
MODEL = Path(os.getenv("VOICE_MODEL", "/srv/models/speaker.onnx"))
ENABLED = os.getenv("VOICE_ID", "true").strip().lower() not in ("0", "false", "no", "off")
THRESHOLD = float(os.getenv("VOICE_THRESHOLD", "0.65"))   # cosine similarity needed for a match
MARGIN = 0.06                                              # …and this much better than the next person
MAX_PRINTS = 12                                            # voiceprints kept per person (newest win)
MIN_SECONDS, MAX_SECONDS = 2.0, 45.0                       # speech used per speaker
_lock = threading.Lock()
_extractor = None


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def init_voice_tables():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS people (
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, name TEXT, note TEXT DEFAULT '',
            created_at TEXT, last_heard TEXT, UNIQUE(user_id, name COLLATE NOCASE))""")
        c.execute("""CREATE TABLE IF NOT EXISTS voiceprints (
            id INTEGER PRIMARY KEY AUTOINCREMENT, person_id INTEGER, user_id INTEGER, rec_id TEXT, label TEXT,
            seconds REAL, emb BLOB, created_at TEXT)""")


def available() -> bool:
    if not ENABLED or not MODEL.exists():
        return False
    try:
        import av  # noqa: F401
        import sherpa_onnx  # noqa: F401
        return True
    except Exception:
        return False


def status() -> dict:
    if not ENABLED:
        return {"available": False, "reason": "Voice recognition is turned off on this server (VOICE_ID=false)."}
    if not MODEL.exists():
        return {"available": False, "reason": "The voice model isn't in this build. Use the official image or set VOICE_MODEL."}
    if not available():
        return {"available": False, "reason": "Voice recognition libraries are missing from this build."}
    return {"available": True, "reason": ""}

# ---------------------------------------------------------------- audio → embeddings
def _get_extractor():
    global _extractor
    if _extractor is None:
        import sherpa_onnx
        _extractor = sherpa_onnx.SpeakerEmbeddingExtractor(
            sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(MODEL), num_threads=2))
    return _extractor


def decode(path: Path):
    """Any audio file → mono float32 samples at 16 kHz."""
    import av
    import numpy as np
    out = []
    with av.open(str(path)) as f:
        stream = next(s for s in f.streams if s.type == "audio")
        rs = av.AudioResampler(format="flt", layout="mono", rate=16000)
        for frame in f.decode(stream):
            for r in rs.resample(frame):
                out.append(r.to_ndarray().reshape(-1))
        for r in rs.resample(None):
            out.append(r.to_ndarray().reshape(-1))
    return np.concatenate(out).astype("float32") if out else np.zeros(0, "float32")


def embed(samples) -> list[float] | None:
    import numpy as np
    if len(samples) < MIN_SECONDS * 16000:
        return None
    with _lock:
        ex = _get_extractor()
        s = ex.create_stream()
        s.accept_waveform(16000, samples)
        s.input_finished()
        e = np.array(ex.compute(s), dtype="float32")
    n = float(np.linalg.norm(e))
    return (e / n).tolist() if n else None


def speaker_samples(samples, segs: list[dict], label: str):
    """Concatenate this speaker's longest stretches of speech, up to MAX_SECONDS."""
    import numpy as np
    mine = sorted((s for s in segs if s["label"] == label and s["end"] - s["start"] >= 0.8),
                  key=lambda s: s["start"] - s["end"])
    parts, total = [], 0.0
    for s in mine:
        a, b = int(s["start"] * 16000), int(s["end"] * 16000)
        if b > len(samples):
            b = len(samples)
        if b - a < 0.8 * 16000:
            continue
        parts.append(samples[a:b])
        total += (b - a) / 16000
        if total >= MAX_SECONDS:
            break
    return (np.concatenate(parts) if parts else np.zeros(0, "float32")), total


def recording_embeddings(folder: Path, rec: dict, labels: list[str] | None = None) -> dict[str, tuple[list, float]]:
    """{label: (embedding, seconds)} for each speaker with enough speech."""
    from .render import segments
    audio = find_audio(folder)
    if not audio:
        return {}
    segs = segments(rec)
    want = labels or sorted({s["label"] for s in segs})
    samples = decode(audio)
    out = {}
    for label in want:
        x, secs = speaker_samples(samples, segs, label)
        e = embed(x) if secs >= MIN_SECONDS else None
        if e:
            out[label] = (e, secs)
    return out

# ---------------------------------------------------------------- people + voiceprints
def person_id(uid: int, name: str) -> int:
    name = name.strip()[:60]
    with db() as c:
        r = c.execute("SELECT id FROM people WHERE user_id=? AND name=? COLLATE NOCASE", (uid, name)).fetchone()
        if r:
            return r["id"]
        return c.execute("INSERT INTO people (user_id, name, created_at) VALUES (?,?,?)", (uid, name, now())).lastrowid


def people(uid: int) -> list[dict]:
    with db() as c:
        rows = c.execute("""SELECT p.*, COUNT(v.id) AS prints, COALESCE(SUM(v.seconds),0) AS seconds
            FROM people p LEFT JOIN voiceprints v ON v.person_id=p.id WHERE p.user_id=?
            GROUP BY p.id ORDER BY COALESCE(p.last_heard, p.created_at) DESC""", (uid,)).fetchall()
    return [dict(r) for r in rows]


def save_print(uid: int, pid: int, rec_id: str, label: str, emb: list, secs: float):
    import numpy as np
    with db() as c:
        c.execute("DELETE FROM voiceprints WHERE user_id=? AND rec_id=? AND label=?", (uid, rec_id, label))
        c.execute("INSERT INTO voiceprints (person_id, user_id, rec_id, label, seconds, emb, created_at) VALUES (?,?,?,?,?,?,?)",
                  (pid, uid, rec_id, label, round(secs, 1), np.array(emb, "float32").tobytes(), now()))
        extra = c.execute("SELECT id FROM voiceprints WHERE person_id=? ORDER BY created_at DESC LIMIT -1 OFFSET ?",
                          (pid, MAX_PRINTS)).fetchall()
        for r in extra:
            c.execute("DELETE FROM voiceprints WHERE id=?", (r["id"],))
        c.execute("UPDATE people SET last_heard=? WHERE id=?", (now(), pid))


def forget_recording(uid: int, rec_id: str):
    with db() as c:
        c.execute("DELETE FROM voiceprints WHERE user_id=? AND rec_id=?", (uid, rec_id))


def match(uid: int, embs: dict[str, tuple[list, float]], skip_people: set[int] = frozenset()) -> dict[str, dict]:
    """Best one-to-one assignment of speakers to known voices: {label: {person_id, name, score}}."""
    import numpy as np
    with db() as c:
        rows = c.execute("SELECT v.person_id, v.emb, p.name FROM voiceprints v JOIN people p ON p.id=v.person_id "
                         "WHERE v.user_id=?", (uid,)).fetchall()
    if not rows or not embs:
        return {}
    by: dict[int, list] = {}
    names = {}
    for r in rows:
        if r["person_id"] in skip_people:
            continue
        by.setdefault(r["person_id"], []).append(np.frombuffer(r["emb"], dtype="float32"))
        names[r["person_id"]] = r["name"]
    pairs = []
    for label, (e, _) in embs.items():
        v = np.array(e, "float32")
        scores = sorted(((float(np.max([p @ v for p in prints])), pid) for pid, prints in by.items()), reverse=True)
        if not scores:
            continue
        best, pid = scores[0]
        second = scores[1][0] if len(scores) > 1 else 0.0
        if best >= THRESHOLD and best - second >= MARGIN:
            pairs.append((best, label, pid))
    out, used = {}, set()
    for score, label, pid in sorted(pairs, reverse=True):
        if label in out or pid in used:
            continue
        out[label] = {"person_id": pid, "name": names[pid], "score": round(score, 3)}
        used.add(pid)
    return out


def hints(uid: int, limit: int = 60) -> str:
    """The People list as context for the AI."""
    ps = people(uid)[:limit]
    if not ps:
        return ""
    lines = [f"- {p['name']}: {p['note']}" if p["note"] else f"- {p['name']}" for p in ps]
    return "People the user knows (use these exact spellings when the transcript points to them):\n" + "\n".join(lines)


# ---------------------------------------------------------------- per-recording speaker sources
def meta_path(folder: Path) -> Path:
    return folder / "speakers_meta.json"


def read_meta(folder: Path) -> dict:
    try:
        return json.loads(meta_path(folder).read_text(encoding="utf-8"))
    except Exception:
        return {}


def write_meta(folder: Path, meta: dict):
    from .render import write_text
    write_text(meta_path(folder), json.dumps(meta, indent=2, ensure_ascii=False))


async def learn(uid: int, rec_id: str, names: dict[str, str]):
    """You named speakers in a recording: remember the people and learn their voices."""
    e = INDEX.get((uid, rec_id))
    if not e:
        return
    folder = Path(e["_folder"])
    meta = read_meta(folder)
    pids = {}
    for label, name in names.items():
        if name.strip():
            pids[label] = person_id(uid, name)
            meta[label] = {"source": "you"}
    write_meta(folder, meta)
    if not pids or not available() or not user_voice_on(uid):
        return
    rec = json.loads((folder / "recording.json").read_text(encoding="utf-8"))
    try:
        embs = await asyncio.to_thread(recording_embeddings, folder, rec, list(pids))
    except Exception as ex:
        log.warning("voiceprint for %s failed: %s", rec_id, ex)
        return
    for label, (emb, secs) in embs.items():
        save_print(uid, pids[label], rec_id, label, emb, secs)
    log.info("learned %d voice(s) from %s", len(embs), rec_id)


def user_voice_on(uid: int) -> bool:
    from .features import user_settings
    return bool(user_settings(uid).get("voice_id", True))

# ---------------------------------------------------------------- endpoints
@router.get("/api/people")
async def api_people(request: Request):
    u = require_user(request)
    from .features import user_settings
    return {"people": people(u["id"]), "voice": status(), "voice_on": bool(user_settings(u["id"]).get("voice_id", True)),
            "threshold": THRESHOLD}


@router.post("/api/people")
async def api_person_add(request: Request):
    u = require_user(request)
    body = await json_body(request)
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "Enter a name")
    pid = person_id(u["id"], name)
    if body.get("note") is not None:
        with db() as c:
            c.execute("UPDATE people SET note=? WHERE id=?", (str(body["note"]).strip()[:200], pid))
    return {"ok": True, "id": pid}


def _propagate_person_rename(uid: int, old_name: str, new_name: str) -> int:
    """Update speakers.json and INDEX across recordings where old_name appears."""
    from .main import index_folder
    from .render import speaker_map, write_text
    changed = 0
    old_l = old_name.strip().lower()
    for (u_, rid), e in list(INDEX.items()):
        if u_ != uid:
            continue
        folder = Path(e["_folder"])
        sm = speaker_map(folder)
        if not sm:
            continue
        hit = False
        for k, v in list(sm.items()):
            if str(v or "").strip().lower() == old_l:
                sm[k] = new_name
                hit = True
        if hit:
            write_text(folder / "speakers.json", json.dumps(sm, indent=2, ensure_ascii=False))
            index_folder(uid, folder)
            changed += 1
    return changed


@router.put("/api/people/{pid}")
async def api_person_edit(request: Request, pid: int):
    u = require_user(request)
    body = await json_body(request)
    propagate = bool(body.get("propagate", True))
    old_name = None
    new_name = None
    merged_into = None
    with db() as c:
        p = c.execute("SELECT * FROM people WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
        if not p:
            raise HTTPException(404, "person not found")
        if "note" in body:
            c.execute("UPDATE people SET note=? WHERE id=?", (str(body["note"] or "").strip()[:200], pid))
        name = (body.get("name") or "").strip()[:60]
        if name and name != p["name"]:
            old_name = p["name"]
            other = c.execute("SELECT id, name FROM people WHERE user_id=? AND name=? COLLATE NOCASE AND id<>?",
                              (u["id"], name, pid)).fetchone()
            if other:  # renaming onto an existing person merges the two
                c.execute("UPDATE voiceprints SET person_id=? WHERE person_id=?", (other["id"], pid))
                c.execute("DELETE FROM people WHERE id=?", (pid,))
                merged_into = other["id"]
                new_name = other["name"]
            else:
                c.execute("UPDATE people SET name=? WHERE id=?", (name, pid))
                new_name = name
    updated_recs = _propagate_person_rename(u["id"], old_name, new_name) if (propagate and old_name and new_name) else 0
    out = {"ok": True, "updated_recordings": updated_recs}
    if merged_into is not None:
        out["merged_into"] = merged_into
    return out


@router.post("/api/people/merge")
async def api_people_merge(request: Request):
    """Merge one or more people (and their voiceprints) into a target person."""
    u = require_user(request)
    body = await json_body(request)
    try:
        target_id = int(body.get("target_id"))
    except (TypeError, ValueError):
        raise HTTPException(400, "Choose a target person to merge into")
    raw_sources = body.get("source_ids") if body.get("source_ids") is not None else (
        [body.get("source_id")] if body.get("source_id") is not None else []
    )
    source_ids = []
    for s in raw_sources:
        try:
            sid = int(s)
        except (TypeError, ValueError):
            continue
        if sid != target_id and sid not in source_ids:
            source_ids.append(sid)
    if not source_ids:
        raise HTTPException(400, "Choose at least one person to merge")

    old_names: list[str] = []
    with db() as c:
        target = c.execute("SELECT * FROM people WHERE id=? AND user_id=?", (target_id, u["id"])).fetchone()
        if not target:
            raise HTTPException(404, "target person not found")
        target_note = (target["note"] or "").strip()
        latest_heard = target["last_heard"] or ""
        merged_count = 0
        for sid in source_ids:
            src = c.execute("SELECT * FROM people WHERE id=? AND user_id=?", (sid, u["id"])).fetchone()
            if not src:
                continue
            old_names.append(src["name"])
            if not target_note and (src["note"] or "").strip():
                target_note = src["note"].strip()
            if (src["last_heard"] or "") > latest_heard:
                latest_heard = src["last_heard"]
            c.execute("UPDATE voiceprints SET person_id=? WHERE person_id=? AND user_id=?", (target_id, sid, u["id"]))
            c.execute("DELETE FROM people WHERE id=? AND user_id=?", (sid, u["id"]))
            merged_count += 1
        if not merged_count:
            raise HTTPException(404, "no matching source people found")
        # Keep the newest MAX_PRINTS voiceprints on the target person
        extra = c.execute("SELECT id FROM voiceprints WHERE person_id=? ORDER BY created_at DESC LIMIT -1 OFFSET ?",
                          (target_id, MAX_PRINTS)).fetchall()
        for r in extra:
            c.execute("DELETE FROM voiceprints WHERE id=?", (r["id"],))
        c.execute("UPDATE people SET note=?, last_heard=? WHERE id=?",
                  (target_note[:200], latest_heard or None, target_id))
        target_name = target["name"]

    updated_recs = sum(_propagate_person_rename(u["id"], old, target_name) for old in old_names)
    log.info("[%s] merged %d person(s) into %r (%d recordings updated)",
             u["username"], merged_count, target_name, updated_recs)
    return {"ok": True, "target_id": target_id, "target_name": target_name,
            "merged": merged_count, "updated_recordings": updated_recs}


@router.get("/api/people/{pid}/dossier")
async def api_person_dossier(request: Request, pid: int):
    """Profile view for one person: their recordings, total speaking time, and open action items."""
    u = require_user(request)
    with db() as c:
        p = c.execute("""SELECT p.*, COUNT(v.id) AS prints, COALESCE(SUM(v.seconds),0) AS voice_seconds
                         FROM people p LEFT JOIN voiceprints v ON v.person_id=p.id
                         WHERE p.id=? AND p.user_id=? GROUP BY p.id""", (pid, u["id"])).fetchone()
    if not p:
        raise HTTPException(404, "person not found")
    person = dict(p)
    pname_l = person["name"].strip().lower()
    from .features import action_items, load
    recs = []
    open_tasks = []
    total_talk_s = 0.0
    for (uid, rid), e in list(INDEX.items()):
        if uid != u["id"]:
            continue
        if not any(s.strip().lower() == pname_l for s in (e.get("speakers") or [])):
            continue
        folder = Path(e["_folder"])
        try:
            _, _, rec, segs = load(u, rid)
        except Exception:
            continue
        talk_s = sum(max(0.0, s["end"] - s["start"]) for s in segs if s["speaker"].strip().lower() == pname_l)
        total_talk_s += talk_s
        recs.append({
            "id": rid, "title": e["title"], "recording_at": e.get("recording_at"),
            "duration": e.get("duration") or 0, "talk_seconds": round(talk_s),
            "preview": e.get("preview") or "",
        })
        for it in action_items(folder, rec, uid=u["id"], rec_id=rid):
            if it.get("done"):
                continue
            if pname_l in (it.get("owner") or "").lower() or pname_l in (it.get("text") or "").lower():
                open_tasks.append({**it, "rec_id": rid, "recording_title": e["title"],
                                   "recording_at": e.get("recording_at")})
    recs.sort(key=lambda r: r.get("recording_at") or "", reverse=True)
    open_tasks.sort(key=lambda t: t.get("recording_at") or "", reverse=True)
    from . import ai
    return {
        "person": person,
        "recordings": recs,
        "recording_count": len(recs),
        "total_talk_seconds": round(total_talk_s),
        "open_tasks": open_tasks,
        "ai_available": ai.available("ask"),
    }


@router.post("/api/people/{pid}/prep")
async def api_person_prep(request: Request, pid: int):
    """Generate an AI Meeting Prep briefing for a person from their recent recordings & open tasks."""
    u = require_user(request)
    with db() as c:
        p = c.execute("SELECT * FROM people WHERE id=? AND user_id=?", (pid, u["id"])).fetchone()
    if not p:
        raise HTTPException(404, "person not found")
    person = dict(p)
    from . import ai
    if not ai.available("ask"):
        raise HTTPException(400, "No AI is configured. An admin can set one up in Settings → AI.")
    from .delivery import best_summary
    from .features import action_items, load, start_job, user_settings

    async def run(job):
        pname = person["name"]
        pname_l = pname.strip().lower()
        job["progress"] = f"Gathering recordings with {pname}…"
        mine = [e for (uid, _), e in list(INDEX.items())
                if uid == u["id"] and any(s.strip().lower() == pname_l for s in (e.get("speakers") or []))]
        mine.sort(key=lambda e: e.get("recording_at") or "", reverse=True)
        if not mine:
            return {"person": pname, "markdown": f"No recordings found with {pname} yet.", "sources": []}
        s = user_settings(u["id"])
        recent = mine[:10]
        blocks, sources = [], []
        budget = max(3000, ai.context_chars("ask") // max(1, len(recent)))
        for idx, e in enumerate(recent, 1):
            _, folder, rec, segs = load(u, e["id"])
            got = best_summary(folder, [s["auto_template"]])
            body = got[1] if got else " ".join(f"{x['speaker']}: {x['text']}" for x in segs)
            items = [i for i in action_items(folder, rec, uid=u["id"], rec_id=e["id"]) if not i.get("done")]
            date = (e.get("recording_at") or "")[:10]
            blocks.append(f"[{idx}] {e['title']} ({date})\n{body[:budget]}"
                          + ("\nOpen action items: " + "; ".join(i["text"] for i in items) if items else ""))
            sources.append({"n": idx, "rec_id": e["id"], "title": e["title"], "date": date, "start": None})
        job["progress"] = f"Writing meeting prep for {pname}…"
        note_line = f"User's note about {pname}: {person['note']}\n" if person.get("note") else ""
        md = await ai.generate("ask", (
            f"Write a concise, actionable **Meeting Prep** briefing for an upcoming conversation with **{pname}** "
            f"based only on the recent recordings below.\n{note_line}"
            "Sections: ## Quick context (2-3 sentences), ## Open commitments & follow-ups, "
            "## Key topics & decisions from recent talks, ## Suggested questions to bring up.\n"
            "Cite recordings inline as [1], [2]. Only include facts from the sources.\n\n"
            + "\n\n".join(blocks)
        ), "You prepare crisp meeting briefings from past recordings.")
        return {"person": pname, "markdown": md.strip(), "sources": sources}

    return start_job(u["id"], "prep", run)


@router.delete("/api/people/{pid}")
async def api_person_delete(request: Request, pid: int):
    u = require_user(request)
    with db() as c:
        n = c.execute("DELETE FROM people WHERE id=? AND user_id=?", (pid, u["id"])).rowcount
        c.execute("DELETE FROM voiceprints WHERE person_id=? AND user_id=?", (pid, u["id"]))
    if not n:
        raise HTTPException(404, "person not found")
    return {"ok": True}


@router.delete("/api/people/{pid}/voice")
async def api_person_forget_voice(request: Request, pid: int):
    u = require_user(request)
    with db() as c:
        c.execute("DELETE FROM voiceprints WHERE person_id=? AND user_id=?", (pid, u["id"]))
    return {"ok": True}


@router.post("/api/people/learn")
async def api_people_learn(request: Request):
    """Learn voices from every recording where speakers already have names."""
    u = require_user(request)
    if not available():
        raise HTTPException(400, status()["reason"])
    from .features import speaker_map, start_job

    async def run(job):
        from .features import load
        mine = [(rid, e) for (uid, rid), e in INDEX.items() if uid == u["id"]]
        done = learned = 0
        for rid, e in mine:
            done += 1
            job["progress"] = f"Listening to recording {done} of {len(mine)}…"
            folder = Path(e["_folder"])
            names = {k: v for k, v in speaker_map(folder).items() if v.strip()}
            if not names or not find_audio(folder):
                continue
            meta = read_meta(folder)
            for label in names:
                meta.setdefault(label, {"source": "you"})
            write_meta(folder, meta)
            try:
                _, _, rec, _ = load(u, rid)
                embs = await asyncio.to_thread(recording_embeddings, folder, rec, list(names))
            except Exception as ex:
                log.info("learn: skipped %s (%s)", rid, ex)
                continue
            for label, (emb, secs) in embs.items():
                save_print(u["id"], person_id(u["id"], names[label]), rid, label, emb, secs)
                learned += 1
        return {"learned": learned, "recordings": done}
    return start_job(u["id"], "voices", run)
