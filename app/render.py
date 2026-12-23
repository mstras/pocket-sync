"""Rendering, file, transcript-edit, and audio transcription helpers."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import httpx


def slug(s: str, n: int = 60) -> str:
    s = re.sub(r"[^\w\s-]", "", s or "").strip()
    return re.sub(r"[\s_]+", "-", s)[:n].strip("-") or "untitled"


def folder_for(root: Path, rec: dict) -> Path:
    when = rec.get("recording_at") or rec.get("created_at") or ""
    date = when[:10] if len(when) >= 10 else "unknown-date"
    return root / date[:4] / f"{date}_{slug(rec.get('title'))}_{rec['id'][:8]}"


def fmt_ts(sec: float) -> str:
    sec = int(sec or 0)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def render_transcript(rec: dict) -> str | None:
    segs = ((rec.get("transcript") or {}).get("segments")) or []
    if not segs:
        return None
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


def find_audio(folder: Path) -> Path | None:
    return next((p for p in folder.glob("audio.*") if not p.name.endswith((".part", ".tmp"))), None)


# ---------------------------------------------------------------- audio transcription
GEMINI_PROMPT = (
    "Transcribe this audio recording verbatim in its original language. "
    "Identify distinct speakers as Speaker 1, Speaker 2, etc. (use real names only if they are "
    "clearly stated in the audio). Start a new paragraph at every speaker change, formatted as:\n"
    "**Speaker N** [HH:MM:SS]\n<text>\n\n"
    "Do not summarize, translate, or add commentary. Mark unintelligible parts as [inaudible]."
)


def gemini_transcribe_sync(audio: Path, api_key: str, model: str, fallbacks: list[str] | None = None,
                           mime_type: str | None = None) -> str:
    """Transcribe with Gemini; retries and falls back to other models when Gemini is overloaded."""
    from google import genai
    from .ai import with_retries_sync

    g = genai.Client(api_key=api_key)
    cfg = {"mime_type": mime_type} if mime_type else None
    f = with_retries_sync(lambda _m: g.files.upload(file=str(audio), config=cfg), [model], "Gemini")
    try:
        for _ in range(120):
            if getattr(f.state, "name", str(f.state)) != "PROCESSING":
                break
            time.sleep(5)
            f = g.files.get(name=f.name)
        resp = with_retries_sync(lambda m: g.models.generate_content(model=m, contents=[GEMINI_PROMPT, f]),
                                 [model] + [x for x in (fallbacks or []) if x != model], "Gemini")
        return (resp.text or "").strip() + "\n"
    finally:
        try:
            g.files.delete(name=f.name)
        except Exception:
            pass


def openai_transcribe_sync(audio: Path, api_key: str, model: str, base_url: str = "https://api.openai.com/v1",
                           mime_type: str | None = None) -> str:
    """Transcribe with OpenAI (Whisper / gpt-4o-transcribe) or an OpenAI-compatible audio endpoint."""
    url = base_url.rstrip("/") + "/audio/transcriptions"
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    with audio.open("rb") as fh:
        files = {"file": (audio.name, fh, mime_type or "audio/mp4")}
        data = {"model": model, "response_format": "verbose_json"}
        with httpx.Client(timeout=600) as c:
            r = c.post(url, headers=headers, data=data, files=files)
            if r.status_code == 400:
                # Some models (e.g. gpt-4o-mini-transcribe) only accept response_format=json
                fh.seek(0)
                r = c.post(url, headers=headers, data={"model": model, "response_format": "json"}, files=files)
            r.raise_for_status()
            payload = r.json()
    segs = payload.get("segments") or []
    if segs:
        lines = []
        for s in segs:
            txt = (s.get("text") or "").strip()
            if not txt:
                continue
            spk = s.get("speaker") or "Speaker 1"
            lines.append(f"**{spk}** [{fmt_ts(float(s.get('start') or 0))}]\n{txt}")
        if lines:
            return "\n\n".join(lines) + "\n"
    txt = (payload.get("text") or "").strip()
    return f"**Speaker 1** [00:00:00]\n{txt}\n" if txt else ""


def transcribe_audio_sync(audio: Path, provider: str, cfg: dict, mime_type: str | None = None) -> str:
    from . import ai
    if provider == "gemini":
        return gemini_transcribe_sync(
            audio, ai.gemini_api_key(cfg), cfg["gemini_model"],
            ai.fallback_models(cfg)[1:], mime_type=mime_type,
        )
    if provider == "openai":
        return openai_transcribe_sync(
            audio, ai.openai_api_key(cfg), cfg.get("openai_transcribe_model") or "whisper-1",
            base_url="https://api.openai.com/v1", mime_type=mime_type,
        )
    if provider == "openai_compat":
        return openai_transcribe_sync(
            audio, ai.compat_api_key(cfg), cfg.get("openai_transcribe_model") or "whisper-1",
            base_url=cfg["openai_compat_url"], mime_type=mime_type,
        )
    raise RuntimeError(f"Audio transcription isn't supported by provider {provider!r}")


def segments(rec: dict) -> list[dict]:
    segs = ((rec.get("transcript") or {}).get("segments")) or []
    if not segs:
        return []
    dur = float(rec.get("duration") or 0)
    max_end = max(float(s.get("end") or 0) for s in segs)
    scale = 1000.0 if dur and max_end > dur * 10 else 1.0
    return [{"start": float(s.get("start") or 0) / scale, "end": float(s.get("end") or 0) / scale,
             "label": str(s.get("speaker") or s.get("speakerName") or "Speaker"),
             "speaker": s.get("speakerName") or s.get("speaker") or "Speaker",
             "text": (s.get("text") or "").strip()} for s in segs if (s.get("text") or "").strip()]


def speaker_map(folder: Path) -> dict:
    """Names the user (or the AI) gave to speaker labels: {label: name}."""
    try:
        return json.loads((folder / "speakers.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def edits_map(folder: Path) -> dict:
    """Per-segment transcript corrections / speaker reassignments: {'0': {'text': ..., 'speaker': ...}}."""
    try:
        data = json.loads((folder / "edits.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def named_segments(rec: dict, folder: Path) -> list[dict]:
    segs = segments(rec)
    names = speaker_map(folder)
    edits = edits_map(folder)
    for i, s in enumerate(segs):
        if names and names.get(s["label"]):
            s["speaker"] = names[s["label"]]
        ed = edits.get(str(i))
        if isinstance(ed, dict):
            if ed.get("text"):
                s["text"] = ed["text"]
                s["edited"] = True
            if ed.get("speaker"):
                s["speaker"] = ed["speaker"]
                s["edited"] = True
    return segs
