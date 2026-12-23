"""Send action items (and summaries) to task and notes apps.

Task apps get one task per action item: Todoist, Google Tasks, Linear, Asana, ClickUp.
Notes apps get one page/note per recording (summary + checklist): Notion, Google Keep.
Each user connects their own account. Google Tasks uses OAuth (an admin adds a Google OAuth client once);
Google Keep only works for Google Workspace accounts, through a service account with domain-wide delegation.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import secrets
import time
from pathlib import Path
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from . import ai
from .features import (action_items, is_processed, load, mark_processed, now_iso, run_extract_actions,
                       set_setting, user_settings)
from .main import db, get_user, json_body, log, require_admin, require_user, setting

router = APIRouter()


def base(provider: str, default: str) -> str:
    return os.getenv(f"INTEG_BASE_{provider.upper()}", default).rstrip("/")


PROVIDERS = {
    "todoist": {"name": "Todoist", "kind": "tasks",
                "fields": [{"key": "token", "label": "API token", "secret": True,
                            "help": "Todoist → Settings → Integrations → Developer → API token"},
                           {"key": "project_id", "label": "Project", "choices": "projects", "optional": True}]},
    "google_tasks": {"name": "Google Tasks", "kind": "tasks", "oauth": "google",
                     "fields": [{"key": "tasklist", "label": "Task list", "choices": "tasklists", "optional": True}]},
    "linear": {"name": "Linear", "kind": "tasks",
               "fields": [{"key": "token", "label": "Personal API key", "secret": True,
                           "help": "Linear → Settings → Account → Security & access → Personal API keys"},
                          {"key": "team_id", "label": "Team", "choices": "teams"}]},
    "asana": {"name": "Asana", "kind": "tasks",
              "fields": [{"key": "token", "label": "Personal access token", "secret": True,
                          "help": "Asana → My settings → Apps → Developer apps → Personal access token"},
                         {"key": "workspace_id", "label": "Workspace", "choices": "workspaces"},
                         {"key": "project_id", "label": "Project", "choices": "projects", "optional": True}]},
    "clickup": {"name": "ClickUp", "kind": "tasks",
                "fields": [{"key": "token", "label": "Personal API token", "secret": True,
                            "help": "ClickUp → Settings → Apps → API token (starts with pk_)"},
                           {"key": "list_id", "label": "List URL or ID",
                            "help": "Open the list in ClickUp and paste its URL"}]},
    "notion": {"name": "Notion", "kind": "notes",
               "fields": [{"key": "token", "label": "Integration secret", "secret": True,
                           "help": "notion.so/profile/integrations → New integration → copy the secret, then share your database with it"},
                          {"key": "database", "label": "Database URL or ID",
                           "help": "Open the database as a full page and paste its URL"}]},
    "google_keep": {"name": "Google Keep", "kind": "notes", "workspace_only": True,
                    "fields": [{"key": "email", "label": "Your Google Workspace email",
                                "help": "Only Google Workspace accounts; an admin must add a service account first"}]},
}


class IntegrationError(HTTPException):
    def __init__(self, msg: str):
        super().__init__(400, msg)


def integ_rows(uid: int) -> dict:
    with db() as c:
        return {r["provider"]: {"config": json.loads(r["config"] or "{}"), "auto_send": bool(r["auto_send"]),
                                "updated_at": r["updated_at"]}
                for r in c.execute("SELECT * FROM integrations WHERE user_id=?", (uid,))}


def save_integ(uid: int, provider: str, cfg: dict, auto_send: bool):
    with db() as c:
        c.execute("""INSERT INTO integrations VALUES (?,?,?,?,?) ON CONFLICT(user_id, provider)
                     DO UPDATE SET config=excluded.config, auto_send=excluded.auto_send, updated_at=excluded.updated_at""",
                  (uid, provider, json.dumps(cfg), int(auto_send), now_iso()))


async def call(method: str, url: str, provider: str, **kw) -> dict | list:
    async with httpx.AsyncClient(timeout=30) as c:
        r = await c.request(method, url, **kw)
    if r.status_code in (401, 403):
        raise IntegrationError(f"{PROVIDERS[provider]['name']} rejected the credentials ({r.status_code}).")
    if r.status_code >= 400:
        try:
            detail = r.json()
        except Exception:
            detail = r.text
        raise IntegrationError(f"{PROVIDERS[provider]['name']} error {r.status_code}: {str(detail)[:300]}")
    return r.json() if r.content else {}

# ---------------------------------------------------------------- per-provider: options (pickers) and sending
async def todoist_options(cfg):
    data = await call("GET", f"{base('todoist', 'https://api.todoist.com')}/api/v1/projects", "todoist",
                      headers={"Authorization": f"Bearer {cfg['token']}"})
    items = data.get("results", []) if isinstance(data, dict) else data
    return {"projects": [{"id": str(p["id"]), "name": p["name"]} for p in items]}


async def todoist_task(cfg, title, desc):
    body = {"content": title, "description": desc}
    if cfg.get("project_id"):
        body["project_id"] = cfg["project_id"]
    r = await call("POST", f"{base('todoist', 'https://api.todoist.com')}/api/v1/tasks", "todoist",
                   headers={"Authorization": f"Bearer {cfg['token']}"}, json=body)
    return str(r.get("id", ""))


LINEAR_Q = "query { viewer { name } teams { nodes { id name key } } }"
LINEAR_M = ("mutation IssueCreate($input: IssueCreateInput!) { issueCreate(input: $input) "
            "{ success issue { id identifier url } } }")


async def linear_gql(cfg, query, variables=None):
    r = await call("POST", f"{base('linear', 'https://api.linear.app')}/graphql", "linear",
                   headers={"Authorization": cfg["token"]}, json={"query": query, "variables": variables or {}})
    if r.get("errors"):
        raise IntegrationError(f"Linear: {r['errors'][0].get('message')}")
    return r.get("data") or {}


async def linear_options(cfg):
    d = await linear_gql(cfg, LINEAR_Q)
    return {"teams": [{"id": t["id"], "name": f"{t['name']} ({t['key']})"} for t in d["teams"]["nodes"]]}


async def linear_task(cfg, title, desc):
    if not cfg.get("team_id"):
        raise IntegrationError("Pick a Linear team in Settings")
    d = await linear_gql(cfg, LINEAR_M, {"input": {"teamId": cfg["team_id"], "title": title[:250], "description": desc}})
    return ((d.get("issueCreate") or {}).get("issue") or {}).get("identifier", "")


async def asana_options(cfg):
    h = {"Authorization": f"Bearer {cfg['token']}"}
    me = await call("GET", f"{base('asana', 'https://app.asana.com')}/api/1.0/users/me", "asana", headers=h)
    out = {"workspaces": [{"id": w["gid"], "name": w["name"]} for w in (me.get("data") or {}).get("workspaces", [])]}
    ws = cfg.get("workspace_id") or (out["workspaces"][0]["id"] if len(out["workspaces"]) == 1 else None)
    if ws:
        pr = await call("GET", f"{base('asana', 'https://app.asana.com')}/api/1.0/projects", "asana", headers=h,
                        params={"workspace": ws, "archived": "false", "limit": 100})
        out["projects"] = [{"id": p["gid"], "name": p["name"]} for p in pr.get("data", [])]
    return out


async def asana_task(cfg, title, desc):
    data = {"name": title, "notes": desc, "workspace": cfg["workspace_id"], "assignee": "me"}
    if cfg.get("project_id"):
        data["projects"] = [cfg["project_id"]]
    r = await call("POST", f"{base('asana', 'https://app.asana.com')}/api/1.0/tasks", "asana",
                   headers={"Authorization": f"Bearer {cfg['token']}"}, json={"data": data})
    return (r.get("data") or {}).get("gid", "")


def clickup_list(v: str) -> str:
    m = re.search(r"/li/(\d+)", v or "") or re.search(r"(\d{5,})\s*$", v or "")
    return m.group(1) if m else (v or "").strip()


async def clickup_options(cfg):
    await call("GET", f"{base('clickup', 'https://api.clickup.com')}/api/v2/user", "clickup",
               headers={"Authorization": cfg["token"]})
    if cfg.get("list_id"):
        lst = await call("GET", f"{base('clickup', 'https://api.clickup.com')}/api/v2/list/{clickup_list(cfg['list_id'])}",
                         "clickup", headers={"Authorization": cfg["token"]})
        return {"list_name": lst.get("name", "")}
    return {}


async def clickup_task(cfg, title, desc):
    r = await call("POST", f"{base('clickup', 'https://api.clickup.com')}/api/v2/list/{clickup_list(cfg['list_id'])}/task",
                   "clickup", headers={"Authorization": cfg["token"]}, json={"name": title, "description": desc})
    return str(r.get("id", ""))

# ---- Notion (API version 2025-09-03: pages are created in a data source)
NOTION_V = "2025-09-03"


def notion_h(cfg):
    return {"Authorization": f"Bearer {cfg['token']}", "Notion-Version": NOTION_V}


def notion_id(v: str) -> str:
    m = re.search(r"([0-9a-f]{32})", (v or "").replace("-", ""))
    if not m:
        raise IntegrationError("That doesn't look like a Notion database URL or ID")
    h = m.group(1)
    return f"{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}"


async def notion_options(cfg):
    nb = base("notion", "https://api.notion.com")
    db_ = await call("GET", f"{nb}/v1/databases/{notion_id(cfg['database'])}", "notion", headers=notion_h(cfg))
    sources = db_.get("data_sources") or []
    if not sources:
        raise IntegrationError("Notion didn't return a data source for that database. Is it shared with your integration?")
    ds = await call("GET", f"{nb}/v1/data_sources/{sources[0]['id']}", "notion", headers=notion_h(cfg))
    title_prop = next((k for k, v in (ds.get("properties") or {}).items() if v.get("type") == "title"), "Name")
    name = "".join(t.get("plain_text", "") for t in db_.get("title") or []) or "Untitled database"
    return {"data_source_id": sources[0]["id"], "title_prop": title_prop, "database_name": name}


def notion_blocks(md: str, items: list[dict], link: str | None, meta: str) -> list[dict]:
    rt = lambda s: [{"type": "text", "text": {"content": s[:1900]}}]
    blocks = [{"object": "block", "type": "paragraph", "paragraph": {"rich_text": rt(meta)}}]
    for line in (md or "").splitlines():
        line = re.sub(r"\*\*(.+?)\*\*", r"\1", line.rstrip())
        if not line.strip():
            continue
        if m := re.match(r"^#{1,2} (.*)", line):
            blocks.append({"object": "block", "type": "heading_2", "heading_2": {"rich_text": rt(m.group(1))}})
        elif m := re.match(r"^#{3,} (.*)", line):
            blocks.append({"object": "block", "type": "heading_3", "heading_3": {"rich_text": rt(m.group(1))}})
        elif m := re.match(r"^\s*[-*] \[( |x|X)\] (.*)", line):
            blocks.append({"object": "block", "type": "to_do",
                           "to_do": {"rich_text": rt(m.group(2)), "checked": m.group(1).lower() == "x"}})
        elif m := re.match(r"^\s*[-*] (.*)", line):
            blocks.append({"object": "block", "type": "bulleted_list_item", "bulleted_list_item": {"rich_text": rt(m.group(1))}})
        else:
            blocks.append({"object": "block", "type": "paragraph", "paragraph": {"rich_text": rt(line)}})
    if items and "action item" not in (md or "").lower():
        blocks.append({"object": "block", "type": "heading_2", "heading_2": {"rich_text": rt("Action items")}})
        blocks += [{"object": "block", "type": "to_do", "to_do": {"rich_text": rt(i["text"]), "checked": i["done"]}}
                   for i in items]
    if link:
        blocks.append({"object": "block", "type": "paragraph",
                       "paragraph": {"rich_text": [{"type": "text", "text": {"content": "Open in Pocket Library",
                                                                              "link": {"url": link}}}]}})
    return blocks[:100]


async def notion_page(cfg, ctx):
    body = {"parent": {"type": "data_source_id", "data_source_id": cfg["data_source_id"]},
            "properties": {cfg.get("title_prop") or "Name": {"title": [{"type": "text", "text": {"content": ctx["title"][:200]}}]}},
            "children": notion_blocks(ctx["summary_md"], ctx["items"], ctx["link"], ctx["meta"])}
    r = await call("POST", f"{base('notion', 'https://api.notion.com')}/v1/pages", "notion", headers=notion_h(cfg), json=body)
    return r.get("url") or r.get("id", "")

# ---- Google (OAuth for Tasks; service account for Keep)
def google_conf() -> dict:
    return json.loads(setting("google") or "{}")


def redirect_uri(request: Request) -> str:
    from .delivery import public_url
    root = public_url() or str(request.base_url).rstrip("/")
    proto = request.headers.get("x-forwarded-proto")
    if proto and not public_url():
        root = re.sub(r"^https?", proto, root)
    return f"{root}/api/integrations/google/callback"


async def google_access_token(uid: int, cfg: dict) -> str:
    if cfg.get("access_token") and cfg.get("expires_at", 0) > time.time() + 60:
        return cfg["access_token"]
    g = google_conf()
    if not (g.get("client_id") and cfg.get("refresh_token")):
        raise IntegrationError("Google Tasks isn't connected. Connect it again in Settings → Integrations.")
    r = await call("POST", f"{base('google_oauth', 'https://oauth2.googleapis.com')}/token", "google_tasks", data={
        "client_id": g["client_id"], "client_secret": g.get("client_secret", ""),
        "refresh_token": cfg["refresh_token"], "grant_type": "refresh_token"})
    cfg["access_token"], cfg["expires_at"] = r["access_token"], time.time() + int(r.get("expires_in", 3600))
    row = integ_rows(uid).get("google_tasks", {})
    save_integ(uid, "google_tasks", cfg, row.get("auto_send", False))
    return cfg["access_token"]


async def gtasks_options(cfg, uid):
    tok = await google_access_token(uid, cfg)
    r = await call("GET", f"{base('google_tasks', 'https://tasks.googleapis.com')}/tasks/v1/users/@me/lists",
                   "google_tasks", headers={"Authorization": f"Bearer {tok}"})
    return {"tasklists": [{"id": t["id"], "name": t["title"]} for t in r.get("items", [])]}


async def gtasks_task(cfg, title, desc, uid):
    tok = await google_access_token(uid, cfg)
    lst = cfg.get("tasklist") or "@default"
    r = await call("POST", f"{base('google_tasks', 'https://tasks.googleapis.com')}/tasks/v1/lists/{lst}/tasks",
                   "google_tasks", headers={"Authorization": f"Bearer {tok}"}, json={"title": title[:1000], "notes": desc[:8000]})
    return r.get("id", "")


_oauth_states: dict[str, tuple[int, float]] = {}


def _prune_oauth_states():
    cutoff = time.time() - 900
    for k in [k for k, (_, ts_) in list(_oauth_states.items()) if ts_ < cutoff]:
        _oauth_states.pop(k, None)


@router.get("/api/integrations/google/start")
async def google_start(request: Request):
    u = require_user(request)
    g = google_conf()
    if not g.get("client_id"):
        raise HTTPException(400, "An admin needs to add a Google OAuth client in Settings → Integrations (admin)")
    _prune_oauth_states()
    state = secrets.token_urlsafe(24)
    _oauth_states[state] = (u["id"], time.time())
    q = urlencode({"client_id": g["client_id"], "redirect_uri": redirect_uri(request), "response_type": "code",
                   "scope": "https://www.googleapis.com/auth/tasks", "access_type": "offline",
                   "prompt": "consent", "state": state, "include_granted_scopes": "true"})
    return RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{q}")


@router.get("/api/integrations/google/callback")
async def google_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    u = require_user(request)
    owner = _oauth_states.pop(state, None)
    if error or not owner or owner[0] != u["id"] or time.time() - owner[1] > 900:
        return RedirectResponse("/#settings:integrations:google-failed")
    g = google_conf()
    r = await call("POST", f"{base('google_oauth', 'https://oauth2.googleapis.com')}/token", "google_tasks", data={
        "code": code, "client_id": g["client_id"], "client_secret": g.get("client_secret", ""),
        "redirect_uri": redirect_uri(request), "grant_type": "authorization_code"})
    if not r.get("refresh_token"):
        return RedirectResponse("/#settings:integrations:google-failed")
    row = integ_rows(u["id"]).get("google_tasks", {"config": {}, "auto_send": False})
    cfg = {**row["config"], "refresh_token": r["refresh_token"], "access_token": r.get("access_token"),
           "expires_at": time.time() + int(r.get("expires_in", 3600))}
    save_integ(u["id"], "google_tasks", cfg, row["auto_send"])
    return RedirectResponse("/#settings:integrations:google-connected")


def keep_token_sync(email: str) -> str:
    from google.auth.transport.requests import Request as GRequest
    from google.oauth2 import service_account

    info = json.loads(google_conf().get("keep_service_account") or "{}")
    if not info:
        raise IntegrationError("An admin needs to add a Google Workspace service account for Keep")
    creds = service_account.Credentials.from_service_account_info(
        info, scopes=["https://www.googleapis.com/auth/keep"], subject=email)
    try:
        creds.refresh(GRequest())
    except Exception as e:
        raise IntegrationError(f"Google refused Keep access for {email}. Keep only works for Google Workspace accounts "
                               f"with domain-wide delegation set up ({e})")
    return creds.token


async def keep_options(cfg):
    tok = await asyncio.to_thread(keep_token_sync, cfg["email"])
    await call("GET", f"{base('google_keep', 'https://keep.googleapis.com')}/v1/notes", "google_keep",
               headers={"Authorization": f"Bearer {tok}"}, params={"pageSize": 1})
    return {}


async def keep_note(cfg, ctx):
    tok = await asyncio.to_thread(keep_token_sync, cfg["email"])
    if ctx["items"]:
        body = {"list": {"listItems": [{"text": {"text": i["text"][:1000]}, "checked": i["done"]} for i in ctx["items"]][:100]}}
    else:
        body = {"text": {"text": (ctx["meta"] + "\n\n" + ctx["summary_md"] + (f"\n\n{ctx['link']}" if ctx["link"] else ""))[:19000]}}
    r = await call("POST", f"{base('google_keep', 'https://keep.googleapis.com')}/v1/notes", "google_keep",
                   headers={"Authorization": f"Bearer {tok}"}, json={"title": ctx["title"][:900], "body": body})
    return r.get("name", "")

# ---------------------------------------------------------------- dispatch
async def options(provider: str, cfg: dict, uid: int) -> dict:
    if provider == "todoist":
        return await todoist_options(cfg)
    if provider == "google_tasks":
        return await gtasks_options(cfg, uid)
    if provider == "linear":
        return await linear_options(cfg)
    if provider == "asana":
        return await asana_options(cfg)
    if provider == "clickup":
        return await clickup_options(cfg)
    if provider == "notion":
        return await notion_options(cfg)
    if provider == "google_keep":
        return await keep_options(cfg)
    raise IntegrationError("unknown app")


async def create_task(provider: str, cfg: dict, uid: int, title: str, desc: str) -> str:
    if provider == "todoist":
        return await todoist_task(cfg, title, desc)
    if provider == "google_tasks":
        return await gtasks_task(cfg, title, desc, uid)
    if provider == "linear":
        return await linear_task(cfg, title, desc)
    if provider == "asana":
        return await asana_task(cfg, title, desc)
    if provider == "clickup":
        return await clickup_task(cfg, title, desc)
    raise IntegrationError("unknown task app")


def rec_context(u: dict, rec_id: str) -> dict:
    from .delivery import best_summary, public_url
    e, folder, rec, _ = load(u, rec_id)
    s = user_settings(u["id"])
    got = best_summary(folder, [s["email_template"], s["auto_template"]])
    when = (e.get("recording_at") or "")[:16].replace("T", " ")
    return {"title": e["title"], "meta": f"{when} · {round((e.get('duration') or 0) / 60)} min"
            + (f" · {', '.join(e['speakers'][:5])}" if e["speakers"] else ""),
            "summary_md": got[1] if got else "", "items": action_items(folder, rec, uid=u["id"], rec_id=rec_id),
            "link": f"{public_url()}/#{rec_id}" if public_url() else None}


def mark_sent(uid, rec_id, provider, key, ext):
    with db() as c:
        c.execute("INSERT OR REPLACE INTO sent_items VALUES (?,?,?,?,?,?)", (uid, rec_id, provider, key, ext, now_iso()))


def already_sent(uid, rec_id, provider) -> set:
    with db() as c:
        return {r["item_key"] for r in c.execute("SELECT item_key FROM sent_items WHERE user_id=? AND rec_id=? AND provider=?",
                                                 (uid, rec_id, provider))}


async def send(uid: int, rec_id: str, provider: str, keys=None) -> dict:
    u = get_user(uid)
    row = integ_rows(uid).get(provider)
    if not row:
        raise IntegrationError(f"{PROVIDERS[provider]['name']} isn't connected")
    ctx = rec_context(u, rec_id)
    cfg = row["config"]
    done = already_sent(uid, rec_id, provider)
    if PROVIDERS[provider]["kind"] == "notes":
        ext = await (notion_page(cfg, ctx) if provider == "notion" else keep_note(cfg, ctx))
        mark_sent(uid, rec_id, provider, "note", ext)
        return {"sent": 1, "skipped": 0, "link": ext if str(ext).startswith("http") else None}
    items = [i for i in ctx["items"] if (keys in (None, "all") or i["key"] in keys) and not i["done"]]
    sent = skipped = 0
    for i in items:
        if i["key"] in done and keys in (None, "all"):
            skipped += 1
            continue
        desc = f"From the recording “{ctx['title']}” ({ctx['meta']})" + (f"\n{ctx['link']}" if ctx["link"] else "")
        if i.get("owner"):
            desc = f"Owner: {i['owner']}\n" + desc
        ext = await create_task(provider, cfg, uid, i["text"], desc)
        mark_sent(uid, rec_id, provider, i["key"], ext)
        sent += 1
    return {"sent": sent, "skipped": skipped}


async def auto_send(uid: int, rec_id: str):
    rows = {p: r for p, r in integ_rows(uid).items() if r["auto_send"]}
    if not rows:
        return
    u = get_user(uid)
    _, folder, rec, segs = load(u, rec_id)
    if not action_items(folder, rec) and ai.available("actions") and segs and not is_processed(uid, rec_id, "actions"):
        mark_processed(uid, rec_id, "actions")
        try:
            await run_extract_actions(uid, rec_id)
        except Exception as ex:
            log.warning("[%s] action-item extraction failed for %s: %s", u["username"], rec_id, ex)
    for provider in rows:
        if PROVIDERS[provider]["kind"] == "notes" and "note" in already_sent(uid, rec_id, provider):
            continue
        try:
            r = await send(uid, rec_id, provider)
            if r["sent"]:
                log.info("[%s] sent %s item(s) from %s to %s", u["username"], r["sent"], rec_id, provider)
        except Exception as ex:
            log.warning("[%s] auto-send to %s failed for %s: %s", u["username"], provider, rec_id,
                        getattr(ex, "detail", ex))

# ---------------------------------------------------------------- endpoints
def public_cfg(provider: str, cfg: dict) -> dict:
    out = {}
    for f in PROVIDERS[provider]["fields"]:
        v = cfg.get(f["key"], "")
        out[f["key"]] = ("•••• " + str(v)[-4:]) if f.get("secret") and v else v
    for k in ("database_name", "list_name"):
        if cfg.get(k):
            out[k] = cfg[k]
    if provider == "google_tasks":
        out["connected"] = bool(cfg.get("refresh_token"))
    return out


@router.get("/api/integrations")
async def api_integrations(request: Request):
    u = require_user(request)
    rows = integ_rows(u["id"])
    g = google_conf()
    return {"providers": [{"id": p, **{k: v for k, v in meta.items()},
                           "connected": p in rows and (p != "google_tasks" or bool(rows[p]["config"].get("refresh_token"))),
                           "auto_send": rows.get(p, {}).get("auto_send", False),
                           "config": public_cfg(p, rows[p]["config"]) if p in rows else {},
                           "available": (p != "google_tasks" or bool(g.get("client_id")))
                           and (p != "google_keep" or bool(g.get("keep_service_account")))}
                          for p, meta in PROVIDERS.items()]}


@router.put("/api/integrations/{provider}")
async def api_integration_save(request: Request, provider: str):
    u = require_user(request)
    if provider not in PROVIDERS:
        raise HTTPException(404, "unknown app")
    body = await json_body(request)
    row = integ_rows(u["id"]).get(provider, {"config": {}, "auto_send": False})
    cfg = dict(row["config"])
    for f in PROVIDERS[provider]["fields"]:
        if f["key"] in body:
            v = str(body[f["key"]] or "").strip()
            if f.get("secret") and (not v or v.startswith("••••")):
                continue  # keep the saved secret
            cfg[f["key"]] = v
    missing = [f["label"] for f in PROVIDERS[provider]["fields"]
               if not f.get("optional") and not f.get("choices") and not cfg.get(f["key"])]
    if missing and provider != "google_tasks":
        raise HTTPException(400, f"Fill in: {', '.join(missing)}")
    if provider == "clickup":
        cfg["list_id"] = clickup_list(cfg.get("list_id", ""))
    opts = await options(provider, cfg, u["id"])
    if provider == "notion":
        cfg.update(opts)
    if provider == "clickup" and opts.get("list_name"):
        cfg["list_name"] = opts["list_name"]
    for key, lst in (("team_id", "teams"), ("workspace_id", "workspaces")):
        if lst in opts and not cfg.get(key) and len(opts[lst]) == 1:
            cfg[key] = opts[lst][0]["id"]
    if provider == "asana" and cfg.get("workspace_id") and "projects" not in opts:
        opts = await asana_options(cfg)
    auto = bool(body.get("auto_send", row["auto_send"]))
    save_integ(u["id"], provider, cfg, auto)
    if auto and not user_settings(u["id"])["automations_since"]:
        from .features import save_user_settings
        save_user_settings(u["id"], {"automations_since": now_iso()})
    return {"ok": True, "options": {k: v for k, v in opts.items() if isinstance(v, list)},
            "config": public_cfg(provider, cfg), "auto_send": auto}


@router.delete("/api/integrations/{provider}")
async def api_integration_delete(request: Request, provider: str):
    u = require_user(request)
    with db() as c:
        c.execute("DELETE FROM integrations WHERE user_id=? AND provider=?", (u["id"], provider))
    return {"ok": True}


@router.post("/api/recordings/{rec_id}/send")
async def api_send(request: Request, rec_id: str):
    u = require_user(request)
    body = await json_body(request)
    provider = body.get("provider")
    if provider not in PROVIDERS:
        raise HTTPException(400, "Pick an app")
    from .main import entry_or_404
    entry_or_404(u, rec_id)
    return await send(u["id"], rec_id, provider, body.get("keys") or "all")


@router.get("/api/admin/google")
async def api_admin_google(request: Request):
    require_admin(request)
    g = google_conf()
    sa = json.loads(g.get("keep_service_account") or "{}")
    return {"client_id": g.get("client_id", ""), "client_secret_set": bool(g.get("client_secret")),
            "redirect_uri": redirect_uri(request), "keep_service_account": sa.get("client_email", "")}


@router.put("/api/admin/google")
async def api_admin_google_save(request: Request):
    require_admin(request)
    body = await json_body(request)
    g = google_conf()
    if "client_id" in body:
        g["client_id"] = str(body["client_id"] or "").strip()
    if body.get("client_secret"):
        g["client_secret"] = str(body["client_secret"]).strip()
    if body.get("keep_service_account"):
        try:
            info = json.loads(body["keep_service_account"])
            assert info.get("type") == "service_account" and info.get("private_key") and info.get("client_email")
        except Exception:
            raise HTTPException(400, "Paste the whole service-account JSON key file")
        g["keep_service_account"] = json.dumps(info)
    if body.get("remove_keep"):
        g.pop("keep_service_account", None)
    set_setting("google", json.dumps(g))
    return await api_admin_google(request)
