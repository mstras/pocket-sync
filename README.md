<p align="center"><img src="docs/logo.svg" width="96" height="96" alt="Pocket Library logo"></p>

<h1 align="center">pocket-sync</h1>

![version](https://img.shields.io/github/v/release/mstras/pocket-sync?label=version) ![image](https://img.shields.io/badge/image-ghcr.io%2Fmstras%2Fpocket--sync-blue) ![license](https://img.shields.io/badge/license-MIT-green)

Mirrors Pocket AI recordings to your own server: audio, Pocket's transcript, summaries and action items, plus the raw JSON. It includes **Pocket Library**, a web page for browsing, searching and playing recordings on desktop and phone. It supports **multiple users**: each person signs in with their own account, connects their own Pocket, and sees only their own recordings.

![Desktop — transcript view](docs/mockups/desktop-transcript-light.png)

<p>
  <img src="docs/mockups/phone-library-light.png" width="250" alt="Phone — library">
  <img src="docs/mockups/phone-transcript-light.png" width="250" alt="Phone — transcript">
  <img src="docs/mockups/phone-settings-light.png" width="250" alt="Phone — settings">
</p>

Every screen is shown under [Screenshots](#screenshots) below. They're taken from the real page running against sample data.

## Screenshots

Taken from the real v1.1.0 page running against sample data (headless Chrome, desktop at 1440×900 and phone at 390×844). The files are in [`docs/mockups/`](docs/mockups).

### Desktop

| Summary — light | Summary — dark |
|---|---|
| <img src="docs/mockups/desktop-summary-light.png" alt="Desktop summary, light"> | <img src="docs/mockups/desktop-summary-dark.png" alt="Desktop summary, dark"> |

| Transcript (follows playback) | Search |
|---|---|
| <img src="docs/mockups/desktop-transcript-light.png" alt="Desktop transcript"> | <img src="docs/mockups/desktop-search-light.png" alt="Desktop search results"> |

| Settings | Users (admin) |
|---|---|
| <img src="docs/mockups/desktop-settings-light.png" alt="Desktop settings"> | <img src="docs/mockups/desktop-users-light.png" alt="Desktop users admin"> |

| Sign in |
|---|
| <img src="docs/mockups/desktop-login-light.png" alt="Desktop sign-in" width="720"> |

### Phone

| Library — light | Library — dark | Connect your Pocket |
|---|---|---|
| <img src="docs/mockups/phone-library-light.png" alt="Phone library, light" width="260"> | <img src="docs/mockups/phone-library-dark.png" alt="Phone library, dark" width="260"> | <img src="docs/mockups/phone-connect-light.png" alt="Phone connect prompt" width="260"> |

| Summary — light | Summary — dark | Transcript — light | Transcript — dark |
|---|---|---|---|
| <img src="docs/mockups/phone-summary-light.png" alt="Phone summary, light" width="200"> | <img src="docs/mockups/phone-summary-dark.png" alt="Phone summary, dark" width="200"> | <img src="docs/mockups/phone-transcript-light.png" alt="Phone transcript, light" width="200"> | <img src="docs/mockups/phone-transcript-dark.png" alt="Phone transcript, dark" width="200"> |

| Settings — light | Settings — dark | Users (admin) |
|---|---|---|
| <img src="docs/mockups/phone-settings-light.png" alt="Phone settings, light" width="260"> | <img src="docs/mockups/phone-settings-dark.png" alt="Phone settings, dark" width="260"> | <img src="docs/mockups/phone-users-light.png" alt="Phone users admin" width="260"> |

## Users

- **Accounts:** username and password, with passwords stored as scrypt hashes. Sessions last `SESSION_DAYS` (30 by default) in a signed HttpOnly cookie. Changing or resetting a password signs that user out everywhere else.
- **Your own Pocket:** each user pastes their own Pocket API key under **Settings → Pocket connection**. pocket-sync checks the key with Pocket before saving it, then starts copying that user's history. The key is never shown again in full.
- **One webhook URL for everyone:** each user adds `https://<your-host>/webhook` in their own Pocket app and saves the signing secret in Settings. Every Pocket webhook has its own secret, so the signature tells pocket-sync which user a delivery belongs to.
- **Admins** (in **Settings → Users**) can add users, reset passwords, and make or remove admins. A removed user's files are moved to `data/removed-users/`, never deleted. Admins can't demote or delete themselves.
- **Separate data:** every API call is scoped to the signed-in user. Opening another user's recording returns 404.

## Pocket Library (web page)

- **Library:** recordings grouped by day, with full-text search across titles, transcripts, summaries, speakers and tags (press `/` to jump to the search box). Filter pills for tags and speakers.
- **Recording view:** play the audio with ±15 s skips and 0.75–2× speed, then use the tabs:
  - **Summary:** Pocket's summary and action-item checklist.
  - **Transcript:** Pocket's transcript. Click a timestamp to jump there; the current line is highlighted and follows playback.
  - **Gemini:** the second transcript, when there is one.
- **Actions:** re-sync one recording, run Gemini on it, download the audio, or check Pocket for new recordings.
- **Phone:** a full-screen list that opens into a recording view with the player pinned to the bottom. You can add it to your home screen and it opens like an app. Light and dark mode follow your system setting.

## Layout on disk

```
data/
  users/
    alice/
      recordings/2026/2026-11-27_Team-sync_ab12cd34/
        audio.m4a  transcript.md  transcript.gemini.md  summary.md  recording.json
      deleted/              # recordings deleted in Pocket get moved here, never removed
    bob/ …
  removed-users/            # files of users an admin removed
  state.db                  # users, sessions secret, sync state
```

## Setup

1. Make a folder for the stack and its data, e.g. `mkdir -p ~/pocket-sync/data && cd ~/pocket-sync`
2. Put [`docker-compose.yml`](docker-compose.yml) and a `.env` (copied from [`.env.example`](.env.example)) in that folder. Set `ADMIN_USERNAME` and `UI_PASSWORD` for the first admin. Add `POCKET_API_KEY` too if you like, or paste it in Settings later.
3. Run `docker compose up -d` (or deploy it as a stack in Portainer, Dockge or similar). The compose file pulls the prebuilt image `ghcr.io/mstras/pocket-sync:1.1.0`. To build from source instead, switch `image:` for `build: .` in the compose file.
4. Point your reverse proxy at port 8095, e.g. `https://pocket.example.com`.
5. Sign in and add the other users under **Settings → Users**. Each of them signs in, pastes their Pocket API key, and optionally sets up the webhook for instant sync (see below).

### Connect your Pocket account

Each user does this for their own account, under **Settings → Pocket connection** in Pocket Library.

1. In the Pocket app, create an API key (format `pk_…`) and paste it into **Pocket API key**. pocket-sync checks the key with Pocket before saving it, then starts copying your history.

### Instant sync with a webhook (optional)

Without a webhook, pocket-sync checks Pocket every 30 minutes (`POLL_INTERVAL_MINUTES`). With one, new recordings show up within seconds.

1. In the Pocket app's **integrations** screen, create a webhook. For the URL, use your pocket-sync address plus `/webhook`, e.g. `https://pocket.example.com/webhook`. **Settings → Pocket connection** shows the exact URL, with a Copy button.
2. **Copy the signing secret right away.** Pocket shows it only once, when the webhook is created, and again only if you rotate it. If you missed it, rotate the secret (or delete and recreate the webhook) to get a new one.
3. If Pocket lets you choose events, pick at least `summary.completed`, `transcript.edited`, `speakers.labeled` and `recording.deleted`. `transcription.completed` is useful too.
4. Paste the secret into **Webhook signing secret** in Settings and press **Save**.

pocket-sync must be reachable from the internet at that URL (for example through your reverse proxy). Deliveries without a valid signature are rejected. Everyone uses the same URL, because each user's secret identifies whose recording it is.

### File ownership (PUID / PGID)

The container starts as root just long enough to create the data folder and give it to `PUID:PGID` (default `1000:1000`). Then it runs the app as that user. You don't need to `chown` anything on the host. To own the files as a different user, set `PUID`/`PGID` in `.env`. Don't use a `user:` line in the compose file; it stops the container from fixing ownership. If the folder is on an NFS or SMB share that refuses ownership changes, set `PUID`/`PGID` to the share's owner.

### Image tags and upgrading

GitHub Actions builds `ghcr.io/mstras/pocket-sync` for amd64 and arm64:

| Tag | Updated when |
|---|---|
| `1.0.0`, `1.0`, `1`, `latest` | a `v1.0.0`-style tag is pushed |
| `edge` | every push to `main` |

To upgrade, bump the tag in `docker-compose.yml` and redeploy. Changes are listed in [CHANGELOG.md](CHANGELOG.md). The running version is shown at the bottom of Settings and at `/healthz`.

### Upgrading from the single-user version

There's nothing to do by hand. On first start, the admin account is created from `ADMIN_USERNAME`/`UI_PASSWORD`/`POCKET_API_KEY`/`POCKET_WEBHOOK_SECRET`, and your existing `data/recordings` and `data/deleted` move into `data/users/<admin>/`. The login page now asks for a username as well as the password. After the first start, the env values above are only defaults; changes in Settings take precedence.

## Endpoints

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /` | session | Pocket Library web page |
| `GET /api/recordings` | session | List and search your recordings (`q`, `tag`, `speaker`, `date_from`, `date_to`) |
| `GET /api/recordings/{id}` | session | Detail: transcript segments, summary, Gemini transcript |
| `GET /api/recordings/{id}/audio` | session | Audio stream (supports seeking) |
| `POST /api/recordings/{id}/sync` · `/gemini` | session | Re-sync one recording / run Gemini on it |
| `GET /api/me` · `PUT/DELETE /api/me/pocket` · `POST /api/me/password` | session | Your account, Pocket connection and password |
| `GET/POST /api/users` · `PATCH/DELETE /api/users/{id}` | admin | Manage users |
| `POST /webhook` | HMAC | Pocket webhooks; the signature picks the user, duplicate deliveries are ignored |
| `POST /sync[?full=true]` | admin session or `Bearer $ADMIN_TOKEN` | Sync every connected user |
| `GET /healthz` | none | Status |

Requests that change things only accept JSON bodies, and login is rate-limited (10 failures per IP per 10 minutes).

## Gemini re-transcription

`GEMINI_API_KEY` is set once by the server owner and shared by all users. With it set, every recording gets a **Gemini** button. Set `TRANSCRIBE_WITH=gemini` as well to run it automatically on every new recording. Pocket's own transcript is always kept.

## Notes

- Pocket API keys are stored in `state.db`. Keep the `data` folder private, and back it up like any other secret store.
- Some details aren't in Pocket's docs: the audio format, the timestamp units, and the shape of the summary data. The code handles the likely variants and always writes the raw `recording.json`. If a summary comes out empty for real recordings, send me one `recording.json` and I'll adjust the parser.
- If an audio file goes missing on disk, the next poll downloads it again.

## License

[MIT](LICENSE) © 2026 mstras. pocket-sync is an independent project and isn't affiliated with Pocket. It uses Pocket's public API under your own account and API key.
