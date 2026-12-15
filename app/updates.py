"""Update check: compares the running version with the latest GitHub release.

The check is a single anonymous request to GitHub's releases API, cached for six hours. Turn it off with
UPDATE_CHECK=false. Only the version number is compared; nothing about this server is sent.
"""
from __future__ import annotations

import os
import re
import time

import httpx
from fastapi import APIRouter, Request

from . import __version__
from .main import log, require_user

router = APIRouter()
REPO = "mstras/pocket-sync"
URL = os.getenv("UPDATE_CHECK_URL", f"https://api.github.com/repos/{REPO}/releases/latest")
ENABLED = os.getenv("UPDATE_CHECK", "true").strip().lower() not in ("0", "false", "no", "off")
TTL = 6 * 3600
_cache: dict = {"at": 0.0, "data": None, "error": None}


def parse(v: str | None) -> tuple:
    """'V1.5.2' / 'v1.5.2' / '1.5.2' → (1, 5, 2). Anything unparsable → ()."""
    m = re.match(r"^\s*[vV]?(\d+)(?:\.(\d+))?(?:\.(\d+))?", v or "")
    return tuple(int(x or 0) for x in m.groups()) if m else ()


async def latest(force: bool = False) -> dict:
    now = time.time()
    if not force and _cache["data"] is not None and now - _cache["at"] < TTL:
        return _cache["data"]
    if not force and _cache["error"] and now - _cache["at"] < 600:  # don't hammer GitHub after a failure
        raise RuntimeError(_cache["error"])
    try:
        async with httpx.AsyncClient(timeout=10, follow_redirects=True) as c:
            r = await c.get(URL, headers={"Accept": "application/vnd.github+json",
                                          "User-Agent": f"pocket-sync/{__version__}"})
        r.raise_for_status()
        j = r.json()
        data = {"tag": j.get("tag_name") or "", "name": j.get("name") or j.get("tag_name") or "",
                "url": j.get("html_url") or f"https://github.com/{REPO}/releases",
                "published_at": j.get("published_at"), "notes": (j.get("body") or "")[:6000]}
        _cache.update(at=now, data=data, error=None)
        return data
    except Exception as ex:
        msg = f"Couldn't reach GitHub ({type(ex).__name__})"
        log.info("update check failed: %s", ex)
        _cache.update(at=now, error=msg)
        raise RuntimeError(msg)


async def status(force: bool = False) -> dict:
    out = {"current": __version__, "enabled": ENABLED, "update_available": False, "latest": None,
           "url": f"https://github.com/{REPO}/releases", "notes": "", "published_at": None, "error": None,
           "checked_at": None}
    if not ENABLED:
        return out
    try:
        d = await latest(force)
        lv = parse(d["tag"])
        out.update(latest=".".join(map(str, lv)) if lv else d["tag"], url=d["url"], notes=d["notes"],
                   published_at=d["published_at"], update_available=bool(lv) and lv > parse(__version__))
    except RuntimeError as ex:
        out["error"] = str(ex)
    out["checked_at"] = _cache["at"] or None
    return out


@router.get("/api/version")
async def api_version(request: Request, check: bool = False):
    u = require_user(request)
    s = await status(force=check and bool(u.get("is_admin")))
    if not u.get("is_admin"):  # only admins can update, so only they get the nudge and the notes
        s.update(update_available=False, notes="", latest=None)
    return s
