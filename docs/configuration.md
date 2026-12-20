# Configuration

pocket-sync is configured in two places:

- **`.env`**: settings for the whole server, read when the container starts. Change a value, then `docker compose up -d` to apply it.
- **Settings in the app**: everything personal (your Pocket key, emails, automations, apps, swipe actions), plus admin settings for AI, email server, Google and users. These are stored in `state.db` and take effect immediately.

Some values can be set in both. Then `.env` is the starting default, and anything an admin saves in **Settings** wins.

Copy [`.env.example`](../.env.example) to `.env` as a starting point. All settings are optional except where noted.

## First admin account

Used only on first start, when the database has no users yet.

| Setting | Default | What it does |
|---|---|---|
| `ADMIN_USERNAME` | `admin` | Username of the first admin. |
| `UI_PASSWORD` | *(empty)* | Their password. If empty, a random one is printed in the logs on first start. |
| `POCKET_API_KEY` | *(empty)* | Connects the admin's Pocket account right away. Each user can also do this in Settings. |
| `POCKET_WEBHOOK_SECRET` | *(empty)* | The admin's webhook signing secret. |

## Server

| Setting | Default | What it does |
|---|---|---|
| `PUID`, `PGID` | `1000` | User and group the app runs as. The data folder is given to them on start. |
| `TZ` | `UTC` | Default time zone for new users (Daily Highlights hour, dates). Each user can change theirs. Example: `America/New_York`. |
| `SESSION_DAYS` | `30` | How long you stay signed in. |
| `ADMIN_TOKEN` | *(empty)* | Lets scripts call `POST /sync` with `Authorization: Bearer <token>` to sync every user. |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR`. |
| `DATA_DIR` | `/data` | Where data is kept inside the container. Change the volume instead of this. |

## Sync from Pocket

| Setting | Default | What it does |
|---|---|---|
| `POLL_INTERVAL_MINUTES` | `30` | How often to check Pocket for new recordings (a webhook makes this mostly unnecessary). |
| `BACKFILL_DAYS` | `3650` | How far back a user's first sync goes. |
| `DOWNLOAD_AUDIO` | `true` | Download each recording's audio. `false` keeps only text (no playback, voice recognition or Gemini transcripts). |
| `INBOX_DIR` | *(empty)* | Also copy each new audio file into this folder (mount it into the container), for example a Speakr auto-process folder. |
| `ALLOW_UNSIGNED_WEBHOOKS` | `false` | Accept webhook deliveries without a valid signature. Only for testing; leave it off. |
| `POCKET_API_BASE` | Pocket's API | Only change if Pocket tells you to. |

## AI

Admins can change all of these later in **Settings → AI**. See [AI features](ai.md).

| Setting | Default | What it does |
|---|---|---|
| `AI_PROVIDER` | `gemini` | Default provider for every AI feature: `gemini` or `ollama`. Each feature can be switched separately in Settings. |
| `GEMINI_API_KEY` | *(empty)* | Your Gemini API key. Needed for Gemini features, Gemini transcripts and transcribing uploads. |
| `GEMINI_MODEL` | `gemini-2.5-flash` | Gemini model for AI features and transcripts. |
| `GEMINI_FALLBACK_MODELS` | `gemini-3.5-flash-lite` | Comma-separated models to try when the main one is overloaded (503) or rate-limited (429). |
| `GEMINI_RETRIES` | `4` | Retries, with increasing waits, before moving to a fallback. |
| `FALLBACK_TO_OLLAMA` | `true` | When every Gemini model fails, use Ollama if one is set up. |
| `OLLAMA_URL` | *(empty)* | Your Ollama server, for example `http://ollama:11434`. |
| `OLLAMA_MODEL` | `llama3.1:8b` | Ollama model to use. |
| `OLLAMA_NUM_CTX` | `16384` | Context window requested from Ollama. |
| `OLLAMA_TIMEOUT` | `600` | Seconds to wait for an Ollama answer. |
| `GEMINI_CONTEXT_CHARS`, `OLLAMA_CONTEXT_CHARS` | `600000`, `24000` | How much text is sent in one request. Longer recordings are condensed in chunks first. |
| `TRANSCRIBE_WITH` | `pocket` | `gemini` makes an extra Gemini transcript of every new recording, for everyone. Users can also turn this on just for themselves. |

## Voice recognition

See [People and voices](people-and-voices.md).

| Setting | Default | What it does |
|---|---|---|
| `VOICE_ID` | `true` | `false` turns voice recognition off for everyone. |
| `VOICE_THRESHOLD` | `0.65` | How similar a voice must be to count as a match (0 to 1). Higher means fewer, surer matches. |
| `VOICE_MODEL` | built in | Path to a different speaker-recognition model (ONNX, as used by sherpa-onnx). |

## Uploads, sharing, Trash

| Setting | Default | What it does |
|---|---|---|
| `UPLOAD_MAX_MB` | `500` | Largest audio file you can upload or share from a phone. Check your reverse proxy's limit too. |
| `IOS_SHORTCUT_URL` | built in | Your own iCloud link for the iPhone Shortcut, instead of the shared one. See [Phone and uploads](phone-and-uploads.md#publishing-your-own-shortcut). |
| `TRASH_DAYS` | `30` | Days a deleted recording stays in Trash before it's deleted for good. |

## Updates

| Setting | Default | What it does |
|---|---|---|
| `UPDATE_CHECK` | `true` | Check GitHub for new releases (one anonymous request every 6 hours) and tell admins in Settings → About. |

## Settings that only live in the app

| Where | What |
|---|---|
| Settings → Account | Pocket API key and webhook secret, password, swipe actions |
| Settings → Summaries | Automations (speaker names, a template for every new recording, Gemini transcripts), your own templates |
| Settings → Email & highlights | Your email address, summary emails, Daily Highlights hour and time zone |
| Settings → Task & notes apps | Connections to Todoist, Google Tasks, Linear, Asana, ClickUp, Notion, Google Keep |
| Settings → Share from your phone | Upload tokens, iPhone and Android setup |
| Settings → People & voices | Your People list, voice recognition on or off |
| Settings → Shared links | Links you've shared |
| Settings → Claude connector | Connected Claude apps and tokens |
| Settings → Users *(admin)* | Add, reset, promote and remove users |
| Settings → AI *(admin)* | Providers, models, fallbacks, which provider each feature uses |
| Settings → Server *(admin)* | SMTP email server and the public address |
| Settings → Google *(admin)* | Google OAuth client (Google Tasks) and Workspace service account (Google Keep) |
