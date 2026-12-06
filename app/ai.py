"""AI provider layer: Gemini (google-genai) or a local Ollama server, chosen per feature.

Admin settings (stored in the settings table under "ai") override the env defaults:
  provider          default provider for every feature: "gemini" | "ollama"
  features          per-feature override, e.g. {"ask": "ollama"}
  gemini_model      e.g. "gemini-2.5-flash"
  ollama_url        e.g. "http://ollama:11434"
  ollama_model      e.g. "llama3.1:8b"
"""
from __future__ import annotations

import asyncio
import json
import os
import re

import httpx

FEATURES = {
    "summaries": "Summary templates",
    "speakers": "Automatic speaker names",
    "ask": "Ask Pocket",
    "research": "Deep Research",
    "infographics": "Infographics",
    "highlights": "Daily Highlights",
    "actions": "Action-item extraction",
}

ENV_DEFAULTS = {
    "provider": os.getenv("AI_PROVIDER", "gemini").lower(),
    "features": {},
    "gemini_model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
    "ollama_url": os.getenv("OLLAMA_URL", ""),
    "ollama_model": os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
}

# How much transcript text to send in one prompt. Gemini has a very long context;
# local models usually don't, so we retrieve/trim more aggressively for Ollama.
CONTEXT_CHARS = {"gemini": int(os.getenv("GEMINI_CONTEXT_CHARS", "600000")),
                 "ollama": int(os.getenv("OLLAMA_CONTEXT_CHARS", "24000"))}


class AIError(RuntimeError):
    pass


def _load_settings() -> dict:
    from .main import setting
    raw = setting("ai")
    cfg = {**ENV_DEFAULTS, "features": dict(ENV_DEFAULTS["features"])}
    if raw:
        try:
            saved = json.loads(raw)
            cfg.update({k: v for k, v in saved.items() if v not in (None, "")})
        except Exception:
            pass
    return cfg


def config() -> dict:
    cfg = _load_settings()
    gemini_key = os.getenv("GEMINI_API_KEY", "")
    cfg["gemini_available"] = bool(gemini_key)
    cfg["ollama_available"] = bool(cfg.get("ollama_url"))
    return cfg


def provider_for(feature: str) -> str | None:
    cfg = config()
    p = (cfg.get("features") or {}).get(feature) or cfg.get("provider") or "gemini"
    if p == "gemini" and cfg["gemini_available"]:
        return "gemini"
    if p == "ollama" and cfg["ollama_available"]:
        return "ollama"
    # fall back to whichever one is configured
    if cfg["gemini_available"]:
        return "gemini"
    if cfg["ollama_available"]:
        return "ollama"
    return None


def available(feature: str) -> bool:
    return provider_for(feature) is not None


def context_chars(feature: str) -> int:
    return CONTEXT_CHARS.get(provider_for(feature) or "ollama", 24000)


async def generate(feature: str, prompt: str, system: str = "", want_json: bool = False,
                   temperature: float = 0.3) -> str:
    """Run one prompt and return the text (or JSON text when want_json)."""
    prov = provider_for(feature)
    if not prov:
        raise AIError("No AI is configured. An admin can set GEMINI_API_KEY or an Ollama URL in Settings → AI.")
    cfg = config()
    if prov == "gemini":
        return await asyncio.to_thread(_gemini, cfg["gemini_model"], prompt, system, want_json, temperature)
    return await _ollama(cfg["ollama_url"], cfg["ollama_model"], prompt, system, want_json, temperature)


async def generate_json(feature: str, prompt: str, system: str = "", temperature: float = 0.2):
    text = await generate(feature, prompt, system, want_json=True, temperature=temperature)
    return parse_json(text)


def parse_json(text: str):
    text = (text or "").strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except Exception:
        # take the outermost {...} or [...]
        for open_c, close_c in (("{", "}"), ("[", "]")):
            a, b = text.find(open_c), text.rfind(close_c)
            if a != -1 and b > a:
                try:
                    return json.loads(text[a:b + 1])
                except Exception:
                    continue
    raise AIError("The AI returned something that isn't valid JSON. Try again, or switch this feature to another model.")


def _gemini(model: str, prompt: str, system: str, want_json: bool, temperature: float) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY", ""))
    conf = types.GenerateContentConfig(
        system_instruction=system or None,
        temperature=temperature,
        response_mime_type="application/json" if want_json else None,
    )
    try:
        resp = client.models.generate_content(model=model, contents=prompt, config=conf)
    except Exception as e:
        raise AIError(f"Gemini error: {e}")
    return resp.text or ""


async def _ollama(url: str, model: str, prompt: str, system: str, want_json: bool, temperature: float) -> str:
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    body = {"model": model, "messages": messages, "stream": False,
            "options": {"temperature": temperature, "num_ctx": int(os.getenv("OLLAMA_NUM_CTX", "16384"))}}
    if want_json:
        body["format"] = "json"
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv("OLLAMA_TIMEOUT", "600"))) as c:
            r = await c.post(f"{url.rstrip('/')}/api/chat", json=body)
            r.raise_for_status()
            return (r.json().get("message") or {}).get("content", "")
    except httpx.HTTPStatusError as e:
        raise AIError(f"Ollama error {e.response.status_code}: {e.response.text[:200]}")
    except Exception as e:
        raise AIError(f"Couldn't reach Ollama at {url}: {e}")


async def test(provider: str) -> str:
    """Quick connectivity check used by the admin Settings page."""
    cfg = config()
    if provider == "gemini":
        if not cfg["gemini_available"]:
            raise AIError("GEMINI_API_KEY is not set on the server")
        return await asyncio.to_thread(_gemini, cfg["gemini_model"], "Reply with the single word: ok", "", False, 0)
    if not cfg["ollama_available"]:
        raise AIError("Set an Ollama URL first")
    return await _ollama(cfg["ollama_url"], cfg["ollama_model"], "Reply with the single word: ok", "", False, 0)
