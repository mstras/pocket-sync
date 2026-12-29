# API

Everything the web app does goes through a JSON API that you can call yourself, for scripts, backups or your own tools.

## Signing in

Most endpoints use the browser's session cookie, `ps_session`. From a script, sign in first and keep the cookie:

```bash
BASE=https://pocket.example.com
curl -c cookies.txt -d "username=alex" -d "password=…" $BASE/login
curl -b cookies.txt $BASE/api/recordings
```

Other ways to authenticate:

| Credential | Works on |
|---|---|
| Session cookie | Everything below, for your own account (admin endpoints need an admin) |
| Upload token `Authorization: Bearer psk_…` (or `?token=psk_…`) | `POST /api/upload` only |
| Connector token or OAuth access token `Authorization: Bearer psk_…` | `POST /mcp` only |
| `Authorization: Bearer $ADMIN_TOKEN` | `POST /sync` only |

Rules:

- Requests that change something must send a JSON body (`Content-Type: application/json`), except uploads, `/login` and the OAuth endpoints. This blocks cross-site form posts.
- Failed sign-ins are rate-limited: 10 per IP address per 10 minutes.
- Errors are returned as `{"detail": "…"}` with a 4xx or 5xx status.

## Background jobs

AI work, voice learning and bulk exports can take a while. Those endpoints return `{"job": "<id>"}` straight away. Poll:

```
GET /api/jobs/{id}
→ {"status": "running" | "done" | "error", "progress": "…", "result": {…}, "error": "…"}
```

## Recordings

| Method | Path | Notes |
|---|---|---|
| GET | `/api/recordings` | List. Query: `q` (search), `tag`, `speaker`, `date_from`, `date_to` (YYYY-MM-DD), `archived=1` for the Archived view |
| GET | `/api/recordings/{id}` | One recording: details, transcript, summary, speakers |
| GET | `/api/recordings/{id}/audio` | The audio, with range support for seeking |
| PUT | `/api/recordings/{id}/title` | `{"title": "…"}`; an empty title goes back to the original |
| POST | `/api/recordings/{id}/title/suggest` | A Pocket-style title from the transcript, `{"title": "…"}`. Nothing is saved. |
| POST | `/api/uploads/retitle` | Write titles for uploads still named after their file (job; result `{renamed, checked}`) |
| POST | `/api/recordings/{id}/sync` | Download it again from Pocket |
| POST | `/api/recordings/{id}/gemini` | Make a Gemini transcript (job) |
| POST | `/api/recordings/{id}/transcribe` | Retry transcribing an upload |
| POST | `/api/sync` | Sync your account from Pocket now |

## Uploads

`POST /api/upload`, multipart form:

| Field | |
|---|---|
| `file` | The audio file (required) |
| `title` | Optional name; otherwise the file name, or an AI title for generic names |
| `recorded_at` | Optional ISO time, for example `2026-12-14T10:02:00Z`. Without it, the date comes from the file's metadata, then its name, then `file_modified`, then now. |
| `file_modified` | Optional: the file's last-modified time in milliseconds since 1970 (the browser's `File.lastModified`) |

Authenticate with an upload token, or with the session cookie plus the header `X-Pocket-Upload: 1`.

```bash
curl -H "Authorization: Bearer psk_…" -F "file=@memo.m4a" -F "title=Call with Acme" \
  $BASE/api/upload
→ {"ok": true, "id": "upl_…", "title": "…", "status": "pending", "url": "https://pocket.example.com/#upl_…",
   "recording_at": "2026-12-14T15:02:11+00:00", "date_source": "metadata" | "filename" | "modified" | "sent" | "upload",
   "message": "Uploaded “…”. It'll be transcribed in a minute or two."}
```

`POST /share-target` is the Android installed app's share target; you won't need to call it.

## Archive, delete and Trash

| Method | Path | Notes |
|---|---|---|
| POST / DELETE | `/api/recordings/{id}/archive` | Archive / move back to the library |
| POST | `/api/recordings/archive` | `{"ids": […], "archived": true}` |
| DELETE | `/api/recordings/{id}` | Move to Trash |
| POST | `/api/recordings/delete` | `{"ids": […]}` |
| GET | `/api/trash` | What's in Trash, and what was deleted for good |
| POST | `/api/trash/{id}/restore` | Restore |
| DELETE | `/api/trash/{id}` | Delete for good |
| DELETE | `/api/trash` | Empty Trash |
| POST | `/api/trash/{id}/resync` | Download a deleted-for-good recording again from Pocket |

## Summaries, speakers and action items

| Method | Path | Notes |
|---|---|---|
| GET | `/api/templates` | Built-in and your own templates |
| POST / PUT / DELETE | `/api/templates[/{tid}]` | `{"name", "category", "instructions"}` |
| GET | `/api/recordings/{id}/summaries` | Summaries written for this recording |
| POST | `/api/recordings/{id}/summaries` | `{"template_id": "meeting_minutes"}` (job) |
| DELETE | `/api/recordings/{id}/summaries/{tid}` | Remove one |
| GET | `/api/recordings/{id}/speakers` | Names, with `source` (`you`, `voice`, `ai`) and `score` |
| PUT | `/api/recordings/{id}/speakers` | `{"Speaker 1": "Alex", "Speaker 2": ""}`; empty clears a name |
| POST | `/api/recordings/{id}/speakers/auto` | Identify speakers (job) |
| GET | `/api/recordings/{id}/actions` | Action items |
| POST | `/api/recordings/{id}/actions/extract` | Find with AI (job) |

## People and voices

| Method | Path | Notes |
|---|---|---|
| GET | `/api/people` | People, voiceprint counts, whether voice recognition is available |
| POST | `/api/people` | `{"name", "note"}` |
| PUT | `/api/people/{pid}` | `{"name"}` or `{"note"}`; renaming onto an existing name merges |
| DELETE | `/api/people/{pid}` | Remove the person and their voiceprints |
| DELETE | `/api/people/{pid}/voice` | Forget their voiceprints |
| POST | `/api/people/learn` | Learn voices from speakers you've named (job) |

## Ask, infographics and highlights

| Method | Path | Notes |
|---|---|---|
| GET | `/api/chats` | Your chats |
| POST | `/api/chats` | `{"rec_id": "…"}` for a recording chat, or `{}` for the whole library |
| GET / DELETE | `/api/chats/{cid}` | Read or delete a chat |
| POST | `/api/chats/{cid}/messages` | `{"content": "…", "mode": "ask" \| "research"}` (job) |
| POST | `/api/chats/{cid}/messages/{mid}/infographic` | Infographic from an answer (job) |
| GET / POST | `/api/recordings/{id}/infographic` | Read / make a recording's infographic (job) |
| GET | `/api/highlights` | Your last 60 days of highlights |
| POST | `/api/highlights` | `{"day": "YYYY-MM-DD", "email": true}`; day defaults to today (job) |

## Export

| Method | Path | Notes |
|---|---|---|
| GET | `/api/recordings/{id}/export/{fmt}` | `fmt`: `pdf`, `docx`, `md`, `txt`, `srt`, `vtt`, `json`, `audio`. Query: `summary` (`auto`, `pocket`, `none` or a template id), `transcript=0` to leave it out |
| POST | `/api/export` | `{"ids": […] or "all", "formats": ["md", "pdf"], "audio": false}` (job; result has `file`) |
| GET | `/api/exports/{file}` | Download the ZIP (kept for a day) |

Back up everything as Markdown with audio:

```bash
JOB=$(curl -sb cookies.txt -H 'Content-Type: application/json' \
  -d '{"ids":"all","formats":["md"],"audio":true}' $BASE/api/export | jq -r .job)
until [ "$(curl -sb cookies.txt $BASE/api/jobs/$JOB | jq -r .status)" != running ]; do sleep 5; done
FILE=$(curl -sb cookies.txt $BASE/api/jobs/$JOB | jq -r .result.file)
curl -b cookies.txt -o "$FILE" $BASE/api/exports/$FILE
```

## Share links

| Method | Path | Notes |
|---|---|---|
| GET | `/api/recordings/{id}/shares` | Links for a recording |
| POST | `/api/recordings/{id}/shares` | `{"parts": ["summary", "actions", "transcript", "audio"], "expires": 1 \| 7 \| 30 \| "never", "summary_key": "pocket"}` |
| GET | `/api/shares` | All your links |
| DELETE | `/api/shares/{sid}` | Turn a link off |
| GET | `/s/{token}`, `/s/{token}/audio` | The public page and its audio (no sign-in) |

## Task and notes apps

| Method | Path | Notes |
|---|---|---|
| GET | `/api/integrations` | Apps and their status |
| PUT | `/api/integrations/{app}` | Save settings, for example `{"token": "…", "project_id": "…", "auto_send": true}` |
| DELETE | `/api/integrations/{app}` | Disconnect |
| POST | `/api/recordings/{id}/send` | `{"provider": "todoist", "keys": "all"}` |
| GET | `/api/integrations/google/start` | Begin Google sign-in (browser) |

App ids: `todoist`, `google_tasks`, `linear`, `asana`, `clickup`, `notion`, `google_keep`.

## Account and settings

| Method | Path | Notes |
|---|---|---|
| GET | `/api/me` | Who you are |
| POST | `/api/me/password` | `{"current", "new"}` |
| PUT / DELETE | `/api/me/pocket` | Save `{"api_key", "webhook_secret"}` / disconnect Pocket |
| GET / PUT | `/api/settings` | Your settings (see the keys in [Configuration](configuration.md)) |
| POST | `/api/email/test` | Send yourself a test email |
| GET / POST | `/api/tokens` | Upload and connector tokens; `{"name", "scope": "upload" \| "connector"}` |
| DELETE | `/api/tokens/{id}` | Revoke |
| GET | `/api/version` | Running version and, for admins, whether an update is available |

## Admin

| Method | Path | Notes |
|---|---|---|
| GET / POST | `/api/users` | List / add `{"username", "password", "is_admin"}` |
| PATCH | `/api/users/{uid}` | `{"password"}` or `{"is_admin"}` |
| DELETE | `/api/users/{uid}` | Remove (files are kept in `data/removed-users/`) |
| GET / PUT | `/api/admin/ai` | AI settings |
| POST | `/api/admin/ai/test` | `{"provider": "gemini" \| "ollama"}` |
| GET / PUT | `/api/admin/email` | SMTP server and public URL |
| GET / PUT | `/api/admin/google` | Google OAuth client and Keep service account |

## Server endpoints

| Method | Path | Notes |
|---|---|---|
| POST | `/webhook` | Pocket's webhook. The HMAC signature identifies the user. |
| POST | `/sync` | Sync everyone. `?full=true` re-checks all history. Admin session or `ADMIN_TOKEN`. |
| GET | `/healthz` | `{"ok", "version", "users", "recordings"}`, no sign-in |
| POST | `/mcp` | Claude connector (MCP Streamable HTTP). See [Claude connector](claude.md). |
| | `/oauth/*`, `/.well-known/*` | OAuth 2.1 for the connector: discovery (RFC 8414, RFC 9728), dynamic client registration (RFC 7591), PKCE S256, refresh-token rotation |
