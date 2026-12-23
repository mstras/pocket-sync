"""OAuth 2.1 for AI connectors (Claude, ChatGPT, and other MCP apps) to connect by URL.

Custom connectors sign in with OAuth: they discover this server from the 401 on /mcp
(RFC 9728 protected-resource metadata), register themselves (RFC 7591 dynamic client registration), send you
to /oauth/authorize to approve read-only access (PKCE, S256 only), then swap the code for a token that they
refresh themselves. Tokens issued here are ordinary connector tokens (read-only), listed in Settings → AI
connectors, where they can be disconnected. Manually created psk_ tokens keep working for Claude Code/Desktop.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from html import escape
from urllib.parse import urlencode, urlparse

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from .main import _session_key, client_ip, current_user, db, get_user, log

router = APIRouter()
SCOPE = "library:read"
ACCESS_TTL = timedelta(hours=24)
REFRESH_TTL = timedelta(days=180)
CODE_TTL = timedelta(minutes=10)
REGISTER_LIMIT_PER_HOUR = 20
_register_hits: dict[str, list[float]] = defaultdict(list)


def now() -> datetime:
    return datetime.now(timezone.utc)


def _hash(v: str) -> str:
    return hashlib.sha256(v.encode()).hexdigest()


def init_oauth_tables():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS oauth_clients (client_id TEXT PRIMARY KEY, name TEXT,
            redirect_uris TEXT, secret_hash TEXT, created_at TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS oauth_codes (code_hash TEXT PRIMARY KEY, client_id TEXT, user_id INTEGER,
            redirect_uri TEXT, challenge TEXT, scope TEXT, expires_at TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS oauth_grants (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            client_id TEXT, token_id INTEGER, refresh_hash TEXT UNIQUE, created_at TEXT, refresh_expires_at TEXT)""")
        cols = [r[1] for r in c.execute("PRAGMA table_info(api_tokens)")]
        if "expires_at" not in cols:
            c.execute("ALTER TABLE api_tokens ADD COLUMN expires_at TEXT")


def prune_stale_clients():
    """Remove unregistered/abandoned dynamic clients older than 7 days that have no active grants or codes."""
    cutoff = (now() - timedelta(days=7)).isoformat()
    with db() as c:
        c.execute("DELETE FROM oauth_codes WHERE expires_at < ?", (now().isoformat(),))
        c.execute("""DELETE FROM oauth_clients WHERE created_at < ?
                     AND client_id NOT IN (SELECT DISTINCT client_id FROM oauth_grants)
                     AND client_id NOT IN (SELECT DISTINCT client_id FROM oauth_codes)""", (cutoff,))


def base_url(request: Request) -> str:
    from .connector import mcp_url
    return mcp_url(request)[:-4]


def oauth_error(code: str, desc: str, status: int = 400):
    return JSONResponse({"error": code, "error_description": desc}, status_code=status,
                        headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------- discovery
@router.get("/.well-known/oauth-protected-resource")
@router.get("/.well-known/oauth-protected-resource/mcp")
async def protected_resource(request: Request):
    b = base_url(request)
    return {"resource": f"{b}/mcp", "authorization_servers": [b], "scopes_supported": [SCOPE],
            "bearer_methods_supported": ["header"], "resource_name": "Pocket Library"}


@router.get("/.well-known/oauth-authorization-server")
@router.get("/.well-known/oauth-authorization-server/mcp")
@router.get("/.well-known/openid-configuration")
async def auth_server(request: Request):
    b = base_url(request)
    return {"issuer": b, "authorization_endpoint": f"{b}/oauth/authorize", "token_endpoint": f"{b}/oauth/token",
            "registration_endpoint": f"{b}/oauth/register", "revocation_endpoint": f"{b}/oauth/revoke",
            "response_types_supported": ["code"], "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"], "scopes_supported": [SCOPE],
            "token_endpoint_auth_methods_supported": ["none", "client_secret_post", "client_secret_basic"]}


# ---------------------------------------------------------------- dynamic client registration
def ok_redirect(uri: str) -> bool:
    u = urlparse(uri)
    if u.scheme == "https" and u.netloc:
        return True
    return u.scheme == "http" and u.hostname in ("localhost", "127.0.0.1", "::1")


@router.post("/oauth/register")
async def register(request: Request):
    ip = client_ip(request)
    t_now = time.time()
    hits = [t for t in _register_hits[ip] if t > t_now - 3600]
    _register_hits[ip] = hits
    if len(_register_hits) > 500:
        for k in [k for k, v in list(_register_hits.items()) if not v or max(v) <= t_now - 3600]:
            _register_hits.pop(k, None)
    if len(hits) >= REGISTER_LIMIT_PER_HOUR:
        return oauth_error("too_many_requests", "Too many client registrations. Try again later.", status=429)
    try:
        body = await request.json()
    except Exception:
        return oauth_error("invalid_client_metadata", "Send JSON")
    uris = body.get("redirect_uris") or []
    if not isinstance(uris, list) or not uris or len(uris) > 10 or not all(isinstance(u, str) and ok_redirect(u) for u in uris):
        return oauth_error("invalid_redirect_uri", "redirect_uris must be https (or http://localhost) URLs")
    method = body.get("token_endpoint_auth_method") or "none"
    if method not in ("none", "client_secret_post", "client_secret_basic"):
        method = "none"
    _register_hits[ip].append(t_now)
    prune_stale_clients()
    client_id = "pl_" + secrets.token_urlsafe(16)
    secret = secrets.token_urlsafe(32) if method != "none" else None
    name = str(body.get("client_name") or "AI Connector")[:80]
    with db() as c:
        c.execute("INSERT INTO oauth_clients VALUES (?,?,?,?,?)",
                  (client_id, name, json.dumps(uris), _hash(secret) if secret else None, now().isoformat()))
    log.info("oauth: registered client %r (%s)", name, ", ".join(urlparse(u).netloc for u in uris))
    out = {"client_id": client_id, "client_id_issued_at": int(now().timestamp()), "client_name": name,
           "redirect_uris": uris, "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"],
           "token_endpoint_auth_method": method, "scope": SCOPE}
    if secret:
        out.update(client_secret=secret, client_secret_expires_at=0)
    return JSONResponse(out, status_code=201)


def client(client_id: str):
    with db() as c:
        return c.execute("SELECT * FROM oauth_clients WHERE client_id=?", (client_id or "",)).fetchone()


# ---------------------------------------------------------------- authorize (your approval)
def _csrf(uid: int, params: str) -> str:
    return hmac.new(_session_key(), f"oauth:{uid}:{params}".encode(), hashlib.sha256).hexdigest()


def _back(redirect_uri: str, **params) -> RedirectResponse:
    sep = "&" if "?" in redirect_uri else "?"
    return RedirectResponse(redirect_uri + sep + urlencode({k: v for k, v in params.items() if v is not None}),
                            status_code=302)


@router.get("/oauth/authorize", response_class=HTMLResponse)
async def authorize(request: Request, response_type: str = "", client_id: str = "", redirect_uri: str = "",
                    code_challenge: str = "", code_challenge_method: str = "", state: str | None = None,
                    scope: str = SCOPE, resource: str | None = None):
    cl = client(client_id)
    if not cl:
        return _page("Can't connect", "This app isn't registered with Pocket Library. Remove the connector "
                     "and add it again.", status=400)
    if redirect_uri not in json.loads(cl["redirect_uris"]):
        return _page("Can't connect", "The app's return address doesn't match what it registered.", status=400)
    if response_type != "code":
        return _back(redirect_uri, error="unsupported_response_type", state=state)
    if not code_challenge or code_challenge_method != "S256":
        return _back(redirect_uri, error="invalid_request", error_description="PKCE with S256 is required", state=state)
    u = current_user(request)
    if not u:
        return RedirectResponse("/login?next=" + _quote(str(request.url.path) + "?" + str(request.url.query)),
                                status_code=303)
    params = urlencode({"client_id": client_id, "redirect_uri": redirect_uri, "code_challenge": code_challenge,
                        "state": state or "", "scope": scope or SCOPE})
    host = urlparse(redirect_uri).hostname or ""
    if host.endswith("claude.ai") or host.endswith("anthropic.com"):
        who = "Claude"
    elif host.endswith("chatgpt.com") or host.endswith("openai.com"):
        who = "ChatGPT"
    else:
        who = escape(cl["name"])
    body = f"""<h1>Connect {who} to Pocket Library?</h1>
      <p class="lead">{who} is asking to read your recordings as <b>{escape(u['username'])}</b>.</p>
      <ul><li>Search your recordings, transcripts, notes and summaries</li><li>Read action items, people and Daily Highlights</li>
        <li><b>Read only</b>: it can't change, delete or share anything</li></ul>
      <p class="small">Returns to <code>{escape(host)}</code>. You can disconnect any time in Settings → AI connectors.</p>
      <form method="post" action="/oauth/authorize">
        <input type="hidden" name="params" value="{escape(params)}"><input type="hidden" name="csrf" value="{_csrf(u['id'], params)}">
        <button name="decision" value="allow" class="primary">Allow</button>
        <button name="decision" value="deny" class="ghost">Cancel</button></form>"""
    return _page(f"Connect {who}", body, raw=True)


@router.post("/oauth/authorize")
async def authorize_decision(request: Request, params: str = Form(...), csrf: str = Form(...),
                             decision: str = Form("deny")):
    u = current_user(request)
    if not u:
        raise HTTPException(401, "not signed in")
    if not hmac.compare_digest(csrf, _csrf(u["id"], params)):
        raise HTTPException(400, "This approval page expired. Start again from your app.")
    from urllib.parse import parse_qs
    p = {k: v[0] for k, v in parse_qs(params, keep_blank_values=True).items()}
    cl = client(p.get("client_id", ""))
    if not cl or p.get("redirect_uri") not in json.loads(cl["redirect_uris"]):
        raise HTTPException(400, "unknown app")
    state = p.get("state") or None
    if decision != "allow":
        return _back(p["redirect_uri"], error="access_denied", state=state)
    code = secrets.token_urlsafe(32)
    with db() as c:
        c.execute("DELETE FROM oauth_codes WHERE expires_at < ?", (now().isoformat(),))
        c.execute("INSERT INTO oauth_codes VALUES (?,?,?,?,?,?,?)",
                  (_hash(code), cl["client_id"], u["id"], p["redirect_uri"], p["code_challenge"], p.get("scope") or SCOPE,
                   (now() + CODE_TTL).isoformat()))
    log.info("[%s] approved OAuth connector for %s", u["username"], cl["name"])
    return _back(p["redirect_uri"], code=code, state=state)


# ---------------------------------------------------------------- token
def _client_auth(request: Request, form) -> tuple[str, str | None]:
    auth = request.headers.get("authorization") or ""
    if auth.lower().startswith("basic "):
        try:
            cid, _, sec = base64.b64decode(auth[6:]).decode().partition(":")
            from urllib.parse import unquote
            return unquote(cid), unquote(sec)
        except Exception:
            return "", None
    return str(form.get("client_id") or ""), (str(form.get("client_secret")) if form.get("client_secret") else None)


def _issue(uid: int, cl, grant_id: int | None = None) -> dict:
    from .connector import _hash as token_hash
    access = "psk_" + secrets.token_urlsafe(32)
    refresh = "plr_" + secrets.token_urlsafe(40)
    exp = (now() + ACCESS_TTL).isoformat()
    with db() as c:
        if grant_id:
            g = c.execute("SELECT * FROM oauth_grants WHERE id=?", (grant_id,)).fetchone()
            c.execute("UPDATE api_tokens SET token_hash=?, hint=?, expires_at=? WHERE id=?",
                      (token_hash(access), access[-4:], exp, g["token_id"]))
            c.execute("UPDATE oauth_grants SET refresh_hash=?, refresh_expires_at=? WHERE id=?",
                      (_hash(refresh), (now() + REFRESH_TTL).isoformat(), grant_id))
        else:
            dt = now()
            name = f"{cl['name']} (connected {dt.strftime('%b')} {dt.day})"
            tid = c.execute("INSERT INTO api_tokens (user_id, name, token_hash, hint, created_at, scope, expires_at) "
                            "VALUES (?,?,?,?,?,?,?)", (uid, name[:60], token_hash(access), access[-4:],
                                                       now().isoformat(), "connector", exp)).lastrowid
            c.execute("INSERT INTO oauth_grants (user_id, client_id, token_id, refresh_hash, created_at, refresh_expires_at) "
                      "VALUES (?,?,?,?,?,?)", (uid, cl["client_id"], tid, _hash(refresh), now().isoformat(),
                                                (now() + REFRESH_TTL).isoformat()))
    return {"access_token": access, "token_type": "Bearer", "expires_in": int(ACCESS_TTL.total_seconds()),
            "refresh_token": refresh, "scope": SCOPE}


@router.post("/oauth/token")
async def token(request: Request):
    form = await request.form()
    cid, secret = _client_auth(request, form)
    cl = client(cid)
    if not cl:
        return oauth_error("invalid_client", "Unknown client", 401)
    if cl["secret_hash"] and (not secret or not hmac.compare_digest(_hash(secret), cl["secret_hash"])):
        return oauth_error("invalid_client", "Wrong client secret", 401)
    gt = form.get("grant_type")
    if gt == "authorization_code":
        code, verifier = str(form.get("code") or ""), str(form.get("code_verifier") or "")
        with db() as c:
            row = c.execute("SELECT * FROM oauth_codes WHERE code_hash=?", (_hash(code),)).fetchone()
            c.execute("DELETE FROM oauth_codes WHERE code_hash=?", (_hash(code),))  # single use
        if not row or row["client_id"] != cid or row["expires_at"] < now().isoformat():
            return oauth_error("invalid_grant", "The code is invalid or expired")
        if form.get("redirect_uri") and form.get("redirect_uri") != row["redirect_uri"]:
            return oauth_error("invalid_grant", "redirect_uri doesn't match")
        expect = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        if not verifier or not hmac.compare_digest(expect, row["challenge"]):
            return oauth_error("invalid_grant", "PKCE check failed")
        if not get_user(row["user_id"]):
            return oauth_error("invalid_grant", "That user no longer exists")
        return JSONResponse(_issue(row["user_id"], cl), headers={"Cache-Control": "no-store"})
    if gt == "refresh_token":
        rt = str(form.get("refresh_token") or "")
        with db() as c:
            g = c.execute("SELECT * FROM oauth_grants WHERE refresh_hash=?", (_hash(rt),)).fetchone()
            alive = g and c.execute("SELECT 1 FROM api_tokens WHERE id=?", (g["token_id"],)).fetchone()
        if not g or not alive or g["client_id"] != cid or g["refresh_expires_at"] < now().isoformat():
            return oauth_error("invalid_grant", "The refresh token is invalid, expired or was disconnected")
        return JSONResponse(_issue(g["user_id"], cl, grant_id=g["id"]), headers={"Cache-Control": "no-store"})
    return oauth_error("unsupported_grant_type", "Use authorization_code or refresh_token")


@router.post("/oauth/revoke")
async def revoke(request: Request):
    form = await request.form()
    t = str(form.get("token") or "")
    from .connector import _hash as token_hash
    with db() as c:
        g = c.execute("SELECT * FROM oauth_grants WHERE refresh_hash=?", (_hash(t),)).fetchone()
        tid = g["token_id"] if g else (c.execute("SELECT id FROM api_tokens WHERE token_hash=?", (token_hash(t),)).fetchone() or [None])[0]
        if tid:
            c.execute("DELETE FROM api_tokens WHERE id=?", (tid,))
            c.execute("DELETE FROM oauth_grants WHERE token_id=?", (tid,))
    return JSONResponse({}, status_code=200)


def forget_token(token_id: int):
    """Disconnecting a token in Settings also kills its refresh token."""
    with db() as c:
        c.execute("DELETE FROM oauth_grants WHERE token_id=?", (token_id,))


# ---------------------------------------------------------------- page
def _quote(s: str) -> str:
    from urllib.parse import quote
    return quote(s, safe="")


def _page(title: str, body: str, raw: bool = False, status: int = 200) -> HTMLResponse:
    inner = body if raw else f"<h1>{escape(title)}</h1><p class='lead'>{escape(body)}</p>"
    return HTMLResponse(f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="light dark">
<title>{escape(title)} · Pocket Library</title><link rel="icon" href="/icon.svg"><style>
:root{{--bg:#f4f1ea;--panel:#fbf9f4;--ink:#1d1b16;--ink2:#5b544a;--ink3:#8f8977;--line:#d3ccbb;--accent:#d2461f;--accent-ink:#fff}}
@media (prefers-color-scheme:dark){{:root{{--bg:#16150f;--panel:#1d1c15;--ink:#efeadc;--ink2:#c5bfae;--ink3:#7f7966;--line:#3a372c;--accent:#ff6a3d;--accent-ink:#1a0d07}}}}
*{{box-sizing:border-box}}body{{margin:0;min-height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--ink);
font:15.5px/1.55 -apple-system,BlinkMacSystemFont,"Inter","Segoe UI",Roboto,sans-serif;padding:24px}}
main{{width:100%;max-width:400px}}.logo{{width:52px;height:52px;border-radius:12px;display:block;margin-bottom:20px}}
h1{{font:500 27px/1.15 "Iowan Old Style",Charter,Georgia,serif;margin:0 0 10px}}.lead{{color:var(--ink2);margin:0 0 14px}}
ul{{margin:0 0 16px;padding:14px 16px 14px 34px;background:var(--panel);border:1px solid var(--line);border-radius:12px}}li{{margin:3px 0}}
.small{{font-size:13px;color:var(--ink3)}}code{{font-size:12.5px}}
button{{width:100%;height:46px;border-radius:10px;font:600 15px/1 inherit;cursor:pointer;margin-top:10px}}
.primary{{border:0;background:var(--accent);color:var(--accent-ink)}}.ghost{{border:1px solid var(--line);background:none;color:var(--ink)}}
</style></head><body><main>
<svg class="logo" viewBox="0 0 64 64" aria-hidden="true"><rect width="64" height="64" rx="14" fill="#1d1b16"/><circle cx="32" cy="32" r="19" fill="none" stroke="#4a4639" stroke-width="4"/><path d="M32 13a19 19 0 0 1 19 19" fill="none" stroke="#f4f1ea" stroke-width="4" stroke-linecap="round"/><circle cx="32" cy="32" r="9" fill="#d2461f"/></svg>
{inner}</main></body></html>""", status_code=status, headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"})
