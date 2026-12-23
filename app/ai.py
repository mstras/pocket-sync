"""AI provider layer: Gemini, OpenAI, Anthropic Claude, OpenAI-compatible endpoints, or local Ollama.

Admin settings (stored in the settings table under "ai") override the env defaults:
  provider               default provider: "gemini" | "openai" | "anthropic" | "openai_compat" | "ollama"
  features               per-feature override, e.g. {"ask": "anthropic", "transcription": "openai"}
  gemini_api_key         optional override of GEMINI_API_KEY env var
  gemini_model           e.g. "gemini-2.5-flash"
  openai_api_key         optional override of OPENAI_API_KEY env var
  openai_model           e.g. "gpt-4o-mini"
  openai_transcribe_model e.g. "gpt-4o-mini-transcribe" or "whisper-1"
  anthropic_api_key      optional override of ANTHROPIC_API_KEY env var
  anthropic_model        e.g. "claude-sonnet-4-5"
  openai_compat_url      e.g. "https://openrouter.ai/api/v1" or "http://lmstudio:1234/v1"
  openai_compat_api_key  optional key for OpenAI-compatible endpoint
  openai_compat_model    e.g. "meta-llama/llama-3.3-70b-instruct"
  ollama_url             e.g. "http://ollama:11434"
  ollama_model           e.g. "llama3.1:8b"
  semantic_search        bool: enable hybrid FTS5 + embedding search
  embedding_provider     "" (auto) | "gemini" | "openai" | "openai_compat" | "ollama"
  embedding_model        optional override for embedding model
"""
from __future__ import annotations

import asyncio
import contextvars
import json
import os
import random
import re
import time

import httpx

PROVIDERS = ("gemini", "openai", "anthropic", "openai_compat", "ollama")
PROVIDER_LABELS = {
    "gemini": "Gemini",
    "openai": "OpenAI",
    "anthropic": "Anthropic Claude",
    "openai_compat": "OpenAI-compatible",
    "ollama": "Ollama",
}

FEATURES = {
    "summaries": "Summary templates",
    "speakers": "Automatic speaker names",
    "ask": "Ask Pocket",
    "research": "Deep Research",
    "infographics": "Infographics",
    "highlights": "Daily Highlights",
    "actions": "Action-item extraction",
    "transcription": "Audio transcription",
}

ENV_DEFAULTS = {
    "provider": os.getenv("AI_PROVIDER", "gemini").lower(),
    "features": {},
    "gemini_api_key": "",
    "gemini_model": os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
    "gemini_fallback_models": os.getenv("GEMINI_FALLBACK_MODELS", "gemini-3.5-flash-lite"),
    "fallback_to_ollama": os.getenv("FALLBACK_TO_OLLAMA", "true").lower() == "true",
    "openai_api_key": "",
    "openai_model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
    "openai_transcribe_model": os.getenv("OPENAI_TRANSCRIBE_MODEL", "whisper-1"),
    "anthropic_api_key": "",
    "anthropic_model": os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"),
    "openai_compat_url": os.getenv("OPENAI_COMPAT_URL", ""),
    "openai_compat_api_key": "",
    "openai_compat_model": os.getenv("OPENAI_COMPAT_MODEL", ""),
    "ollama_url": os.getenv("OLLAMA_URL", ""),
    "ollama_model": os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
    "semantic_search": os.getenv("SEMANTIC_SEARCH", "false").lower() == "true",
    "embedding_provider": os.getenv("EMBEDDING_PROVIDER", "").lower(),
    "embedding_model": os.getenv("EMBEDDING_MODEL", ""),
}

CONTEXT_CHARS = {
    "gemini": int(os.getenv("GEMINI_CONTEXT_CHARS", "600000")),
    "openai": int(os.getenv("OPENAI_CONTEXT_CHARS", "300000")),
    "anthropic": int(os.getenv("ANTHROPIC_CONTEXT_CHARS", "400000")),
    "openai_compat": int(os.getenv("OPENAI_COMPAT_CONTEXT_CHARS", "120000")),
    "ollama": int(os.getenv("OLLAMA_CONTEXT_CHARS", "24000")),
}


class AIError(RuntimeError):
    pass


class GeminiBusy(AIError):
    pass


PROGRESS: contextvars.ContextVar = contextvars.ContextVar("ai_progress", default=None)


def report(msg: str):
    cb = PROGRESS.get()
    if cb:
        cb(msg)


RETRY_CODES = {408, 429, 500, 502, 503, 504, 529}
RETRIES = int(os.getenv("GEMINI_RETRIES", "4"))


def retryable(e: Exception) -> bool:
    code = getattr(e, "code", None) or getattr(e, "status_code", None)
    if code in RETRY_CODES:
        return True
    s = str(e).upper()
    return any(k in s for k in ("UNAVAILABLE", "RESOURCE_EXHAUSTED", "OVERLOADED", "HIGH DEMAND",
                                "DEADLINE_EXCEEDED", "TRY AGAIN LATER", "RATE LIMIT"))


def fallback_models(cfg: dict) -> list[str]:
    primary = cfg["gemini_model"]
    extra = [m.strip() for m in str(cfg.get("gemini_fallback_models") or "").split(",") if m.strip()]
    return [primary] + [m for m in extra if m != primary]


def backoff(attempt: int) -> float:
    return min(30.0, 2 ** attempt + random.uniform(0, 1.5))


def with_retries_sync(fn, models: list[str], label: str = "Gemini"):
    last = None
    for mi, model in enumerate(models):
        tries = RETRIES if mi == 0 else 2
        for attempt in range(1, tries + 1):
            try:
                return fn(model)
            except Exception as e:  # noqa: BLE001
                if not retryable(e):
                    raise
                last = e
                if attempt < tries:
                    wait = backoff(attempt)
                    report(f"{label} is busy (high demand). Retrying in {int(wait)} s, attempt {attempt + 1} of {tries}…")
                    time.sleep(wait)
        if mi + 1 < len(models):
            report(f"{model} is still busy; trying {models[mi + 1]}…")
    raise GeminiBusy(busy_message(models, last))


def busy_message(models: list[str], last: Exception | None) -> str:
    tried = " and ".join(models)
    code = getattr(last, "code", None) or "503"
    return (f"Gemini is overloaded right now ({code}) and was still busy after several tries on {tried}. "
            "Google says these spikes are usually temporary: try again in a few minutes. An admin can also add "
            "fallback models or switch this feature to another provider in Settings → AI.")


def _load_settings() -> dict:
    from .main import setting
    raw = setting("ai")
    cfg = {**ENV_DEFAULTS, "features": dict(ENV_DEFAULTS["features"])}
    if raw:
        try:
            saved = json.loads(raw)
            for k, v in saved.items():
                if k == "features" and isinstance(v, dict):
                    cfg["features"] = dict(v)
                elif isinstance(v, bool):
                    cfg[k] = v
                elif v not in (None, ""):
                    cfg[k] = v
        except Exception:
            pass
    return cfg


def gemini_api_key(cfg: dict | None = None) -> str:
    c = cfg if cfg is not None else _load_settings()
    return (c.get("gemini_api_key") or os.getenv("GEMINI_API_KEY", "")).strip()


def openai_api_key(cfg: dict | None = None) -> str:
    c = cfg if cfg is not None else _load_settings()
    return (c.get("openai_api_key") or os.getenv("OPENAI_API_KEY", "")).strip()


def anthropic_api_key(cfg: dict | None = None) -> str:
    c = cfg if cfg is not None else _load_settings()
    return (c.get("anthropic_api_key") or os.getenv("ANTHROPIC_API_KEY", "")).strip()


def compat_api_key(cfg: dict | None = None) -> str:
    c = cfg if cfg is not None else _load_settings()
    return (c.get("openai_compat_api_key") or os.getenv("OPENAI_COMPAT_API_KEY", "")).strip()


def config() -> dict:
    cfg = _load_settings()
    cfg["gemini_available"] = bool(gemini_api_key(cfg))
    cfg["openai_available"] = bool(openai_api_key(cfg))
    cfg["anthropic_available"] = bool(anthropic_api_key(cfg))
    cfg["openai_compat_available"] = bool((cfg.get("openai_compat_url") or "").strip()
                                          and (cfg.get("openai_compat_model") or "").strip())
    cfg["ollama_available"] = bool((cfg.get("ollama_url") or "").strip())
    return cfg


def public_config() -> dict:
    """Config safe to return to the Admin UI (masks all API keys)."""
    cfg = config()
    out = {k: v for k, v in cfg.items() if not k.endswith("_api_key")}
    for k, fn in (
        ("gemini_key_set", gemini_api_key),
        ("openai_key_set", openai_api_key),
        ("anthropic_key_set", anthropic_api_key),
        ("openai_compat_key_set", compat_api_key),
    ):
        val = fn(cfg)
        out[k] = bool(val)
        out[k.replace("_set", "_hint")] = f"•••• {val[-4:]}" if len(val) >= 4 else ("set" if val else "")
    out["providers"] = PROVIDER_LABELS
    out["feature_names"] = FEATURES
    return out


def _is_available(cfg: dict, prov: str) -> bool:
    return bool(cfg.get(f"{prov}_available"))


def provider_for(feature: str) -> str | None:
    cfg = config()
    if feature == "transcription":
        return transcription_provider(cfg)[0]
    p = (cfg.get("features") or {}).get(feature) or cfg.get("provider") or "gemini"
    if p in PROVIDERS and _is_available(cfg, p):
        return p
    for cand in PROVIDERS:
        if _is_available(cfg, cand):
            return cand
    return None


def transcription_provider(cfg: dict | None = None) -> tuple[str | None, dict]:
    """Audio transcription supports Gemini, OpenAI (Whisper/gpt-4o-transcribe), or OpenAI-compatible."""
    c = cfg if cfg is not None else config()
    pref = (c.get("features") or {}).get("transcription") or c.get("provider") or "gemini"
    order = [pref] + [p for p in ("gemini", "openai", "openai_compat") if p != pref]
    for p in order:
        if p in ("gemini", "openai", "openai_compat") and _is_available(c, p):
            return p, c
    return None, c


def available(feature: str) -> bool:
    return provider_for(feature) is not None


def context_chars(feature: str) -> int:
    return CONTEXT_CHARS.get(provider_for(feature) or "ollama", 24000)


def semantic_enabled() -> bool:
    cfg = config()
    if not cfg.get("semantic_search"):
        return False
    return _embedding_provider(cfg) is not None


def _embedding_provider(cfg: dict) -> str | None:
    pref = (cfg.get("embedding_provider") or "").strip().lower()
    order = ([pref] if pref in ("gemini", "openai", "openai_compat", "ollama") else []) + [
        "gemini", "openai", "openai_compat", "ollama"
    ]
    for p in order:
        if _is_available(cfg, p):
            return p
    return None


def embedding_model_label() -> str:
    cfg = config()
    p = _embedding_provider(cfg) or "none"
    m = (cfg.get("embedding_model") or "").strip()
    defaults = {
        "gemini": "text-embedding-004",
        "openai": "text-embedding-3-small",
        "openai_compat": "text-embedding-3-small",
        "ollama": "nomic-embed-text",
    }
    return f"{p}:{m or defaults.get(p, '')}"


async def generate(feature: str, prompt: str, system: str = "", want_json: bool = False,
                   temperature: float = 0.3) -> str:
    """Run one prompt and return the text (or JSON text when want_json)."""
    prov = provider_for(feature)
    if not prov:
        raise AIError("No AI is configured. An admin can add an API key or Ollama URL in Settings → AI.")
    cfg = config()
    if prov == "gemini":
        try:
            return await _gemini_resilient(cfg, prompt, system, want_json, temperature)
        except GeminiBusy:
            if cfg.get("fallback_to_ollama") and cfg["ollama_available"]:
                report("Gemini is still busy; using Ollama instead…")
                return await _ollama(cfg["ollama_url"], cfg["ollama_model"], prompt, system, want_json, temperature)
            raise
    if prov == "openai":
        return await _openai_chat("https://api.openai.com/v1", openai_api_key(cfg), cfg["openai_model"],
                                  prompt, system, want_json, temperature, label="OpenAI")
    if prov == "anthropic":
        return await _anthropic_chat(anthropic_api_key(cfg), cfg["anthropic_model"],
                                     prompt, system, want_json, temperature)
    if prov == "openai_compat":
        return await _openai_chat(cfg["openai_compat_url"], compat_api_key(cfg), cfg["openai_compat_model"],
                                  prompt, system, want_json, temperature, label="OpenAI-compatible AI")
    return await _ollama(cfg["ollama_url"], cfg["ollama_model"], prompt, system, want_json, temperature)


async def _gemini_resilient(cfg, prompt, system, want_json, temperature) -> str:
    key = gemini_api_key(cfg)
    models = fallback_models(cfg)
    last = None
    for mi, model in enumerate(models):
        tries = RETRIES if mi == 0 else 2
        for attempt in range(1, tries + 1):
            try:
                return await asyncio.to_thread(_gemini_once, key, model, prompt, system, want_json, temperature)
            except Exception as e:  # noqa: BLE001
                if not retryable(e):
                    raise AIError(f"Gemini error: {e}")
                last = e
                if attempt < tries:
                    wait = backoff(attempt)
                    report(f"Gemini is busy (high demand). Retrying in {int(wait)} s, attempt {attempt + 1} of {tries}…")
                    await asyncio.sleep(wait)
        if mi + 1 < len(models):
            report(f"{model} is still busy; trying {models[mi + 1]}…")
    raise GeminiBusy(busy_message(models, last))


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
        for open_c, close_c in (("{", "}"), ("[", "]")):
            a, b = text.find(open_c), text.rfind(close_c)
            if a != -1 and b > a:
                try:
                    return json.loads(text[a:b + 1])
                except Exception:
                    continue
    raise AIError("The AI returned something that isn't valid JSON. Try again, or switch this feature to another model.")


def _gemini_once(api_key: str, model: str, prompt: str, system: str, want_json: bool, temperature: float) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    conf = types.GenerateContentConfig(
        system_instruction=system or None,
        temperature=temperature,
        response_mime_type="application/json" if want_json else None,
    )
    resp = client.models.generate_content(model=model, contents=prompt, config=conf)
    return resp.text or ""


async def _openai_chat(base_url: str, api_key: str, model: str, prompt: str, system: str,
                       want_json: bool, temperature: float, label: str = "OpenAI") -> str:
    url = base_url.rstrip("/")
    if not url.endswith("/chat/completions"):
        url = url + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": prompt}]
    body: dict = {"model": model, "messages": messages, "temperature": temperature}
    if want_json:
        body["response_format"] = {"type": "json_object"}
    last_err = None
    for attempt in range(1, 4):
        try:
            async with httpx.AsyncClient(timeout=float(os.getenv("AI_TIMEOUT", "180"))) as c:
                r = await c.post(url, headers=headers, json=body)
                if r.status_code in RETRY_CODES:
                    last_err = f"HTTP {r.status_code}"
                    if attempt < 3:
                        wait = backoff(attempt)
                        report(f"{label} is busy ({r.status_code}). Retrying in {int(wait)} s…")
                        await asyncio.sleep(wait)
                        continue
                if r.status_code == 400 and want_json and "response_format" in body:
                    # Some OpenAI-compatible servers don't support response_format
                    body.pop("response_format", None)
                    continue
                r.raise_for_status()
                data = r.json()
                return (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
        except httpx.HTTPStatusError as e:
            raise AIError(f"{label} error {e.response.status_code}: {e.response.text[:240]}")
        except Exception as e:
            last_err = str(e)
            if attempt >= 3:
                raise AIError(f"Couldn't reach {label}: {e}")
            await asyncio.sleep(backoff(attempt))
    raise AIError(f"{label} stayed busy ({last_err}). Try again in a moment.")


async def _anthropic_chat(api_key: str, model: str, prompt: str, system: str,
                          want_json: bool, temperature: float) -> str:
    url = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/") + "/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    sys_txt = system or ""
    if want_json:
        sys_txt = (sys_txt + "\n" if sys_txt else "") + "Respond with valid JSON only, no markdown fences or commentary."
    body: dict = {
        "model": model,
        "max_tokens": int(os.getenv("ANTHROPIC_MAX_TOKENS", "8192")),
        "temperature": temperature,
        "messages": [{"role": "user", "content": prompt}],
    }
    if sys_txt:
        body["system"] = sys_txt
    last_err = None
    for attempt in range(1, 4):
        try:
            async with httpx.AsyncClient(timeout=float(os.getenv("AI_TIMEOUT", "180"))) as c:
                r = await c.post(url, headers=headers, json=body)
                if r.status_code in RETRY_CODES:
                    last_err = f"HTTP {r.status_code}"
                    if attempt < 3:
                        wait = backoff(attempt)
                        report(f"Claude is busy ({r.status_code}). Retrying in {int(wait)} s…")
                        await asyncio.sleep(wait)
                        continue
                r.raise_for_status()
                data = r.json()
                parts = [b.get("text", "") for b in (data.get("content") or []) if b.get("type") == "text"]
                return "\n".join(parts)
        except httpx.HTTPStatusError as e:
            raise AIError(f"Anthropic error {e.response.status_code}: {e.response.text[:240]}")
        except Exception as e:
            last_err = str(e)
            if attempt >= 3:
                raise AIError(f"Couldn't reach Anthropic: {e}")
            await asyncio.sleep(backoff(attempt))
    raise AIError(f"Anthropic stayed busy ({last_err}). Try again in a moment.")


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


async def embed_texts(texts: list[str]) -> list[list[float]] | None:
    """Compute vector embeddings using the configured provider for hybrid semantic search."""
    if not texts:
        return []
    cfg = config()
    prov = _embedding_provider(cfg)
    if not prov:
        return None
    custom_model = (cfg.get("embedding_model") or "").strip()
    if prov == "gemini":
        key = gemini_api_key(cfg)
        model = custom_model or "text-embedding-004"

        def _gem_embed():
            from google import genai
            client = genai.Client(api_key=key)
            resp = client.models.embed_content(model=model, contents=texts)
            return [list(e.values) for e in (resp.embeddings or [])]

        return await asyncio.to_thread(_gem_embed)
    if prov in ("openai", "openai_compat"):
        base_url = "https://api.openai.com/v1" if prov == "openai" else cfg["openai_compat_url"].rstrip("/")
        key = openai_api_key(cfg) if prov == "openai" else compat_api_key(cfg)
        model = custom_model or "text-embedding-3-small"
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        async with httpx.AsyncClient(timeout=60) as c:
            r = await c.post(f"{base_url}/embeddings", headers=headers, json={"model": model, "input": texts})
            r.raise_for_status()
            data = sorted(r.json().get("data") or [], key=lambda x: x.get("index", 0))
            return [d["embedding"] for d in data]
    if prov == "ollama":
        model = custom_model or "nomic-embed-text"
        async with httpx.AsyncClient(timeout=120) as c:
            r = await c.post(f"{cfg['ollama_url'].rstrip('/')}/api/embed", json={"model": model, "input": texts})
            r.raise_for_status()
            return r.json().get("embeddings") or []
    return None


async def test(provider: str) -> str:
    """Quick connectivity check used by the admin Settings page."""
    cfg = config()
    if provider == "gemini":
        if not cfg["gemini_available"]:
            raise AIError("Set a Gemini API key first (in Settings → AI or GEMINI_API_KEY in .env)")
        try:
            return await asyncio.to_thread(_gemini_once, gemini_api_key(cfg), cfg["gemini_model"],
                                           "Reply with the single word: ok", "", False, 0)
        except Exception as e:  # noqa: BLE001
            raise AIError(("Gemini is overloaded right now; your key and model look fine. " if retryable(e) else "")
                          + f"Gemini error: {e}")
    if provider == "openai":
        if not cfg["openai_available"]:
            raise AIError("Set an OpenAI API key first")
        return await _openai_chat("https://api.openai.com/v1", openai_api_key(cfg), cfg["openai_model"],
                                  "Reply with the single word: ok", "", False, 0, label="OpenAI")
    if provider == "anthropic":
        if not cfg["anthropic_available"]:
            raise AIError("Set an Anthropic API key first")
        return await _anthropic_chat(anthropic_api_key(cfg), cfg["anthropic_model"],
                                     "Reply with the single word: ok", "", False, 0)
    if provider == "openai_compat":
        if not cfg["openai_compat_available"]:
            raise AIError("Set an OpenAI-compatible URL and model first")
        return await _openai_chat(cfg["openai_compat_url"], compat_api_key(cfg), cfg["openai_compat_model"],
                                  "Reply with the single word: ok", "", False, 0, label="OpenAI-compatible AI")
    if provider == "ollama":
        if not cfg["ollama_available"]:
            raise AIError("Set an Ollama URL first")
        return await _ollama(cfg["ollama_url"], cfg["ollama_model"], "Reply with the single word: ok", "", False, 0)
    raise AIError(f"Unknown provider: {provider}")
