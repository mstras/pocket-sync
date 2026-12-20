# Troubleshooting

Start with the logs. They say what went wrong in plain words:

```bash
docker compose logs -f pocket-sync
```

For more detail, set `LOG_LEVEL=DEBUG` in `.env` and run `docker compose up -d`.

## Starting up

| What you see | What to do |
|---|---|
| `PermissionError: … /data/…` | The data folder belongs to another user. Remove any `user:` line from the compose file and let `PUID`/`PGID` handle it. On NFS or SMB shares that refuse ownership changes, set `PUID`/`PGID` to the share's owner. |
| I don't know the admin password | If `UI_PASSWORD` was empty, a random password was printed in the logs on first start: `docker compose logs pocket-sync \| grep -i password`. Otherwise ask another admin to **Reset password** in Settings → Users. |
| The page doesn't load | Check `docker compose ps` shows it running, and try `http://<server>:8095/healthz`. If that works, the problem is your reverse proxy. |
| Voice recognition says it's unavailable | The model is built into the image at `/srv/models/speaker.onnx`. If you set `VOICE_MODEL`, check the path. On a custom build, the image needs internet access at build time to download it. |

## Syncing from Pocket

| What you see | What to do |
|---|---|
| "Pocket didn't accept that API key" | Create a new key in the Pocket app (it starts with `pk_`) and paste it without spaces. |
| New recordings take up to 30 minutes | That's the polling interval. Set up the [webhook](install.md#instant-sync-with-a-webhook-optional) for instant sync, or press ↻. |
| Webhook deliveries are rejected (401) | The signing secret in **Settings → Account** doesn't match Pocket's. Rotate the secret in Pocket and paste the new one. |
| Webhook never arrives | `https://pocket.example.com/webhook` must be reachable from the internet. If your proxy has a sign-in, let `/webhook` through. |
| An old recording is missing | Ask an admin to run a full sync (`POST /sync?full=true`), or check `BACKFILL_DAYS`. If you deleted it here, it's in Trash or under **Deleted for good**. |
| A recording looks wrong | **Re-sync** on the recording downloads it again. If it's still wrong, open an issue and attach its `recording.json`. |
| Recordings deleted in Pocket disappeared | They're moved to `data/users/<you>/deleted/`, never removed. |

## AI

| What you see | What to do |
|---|---|
| AI buttons are missing | No AI is set up. An admin adds `GEMINI_API_KEY` or an Ollama URL (Settings → AI). |
| "Gemini is busy" / 503 / 429 | Pocket Library retries, then uses your fallback models and Ollama. If it keeps failing, add fallbacks in Settings → AI, or try later. |
| Ollama times out | Use a smaller model, raise `OLLAMA_TIMEOUT`, or lower `OLLAMA_NUM_CTX`. Check that Pocket Library can reach Ollama's URL from inside the container (`localhost` won't work; use the host's IP or the container name). |
| Summaries are thin or miss things | Try Gemini, a larger Ollama model, or a more specific template. Summaries only use what's in the transcript; a Gemini transcript can help with poor audio. |
| Automations didn't run on old recordings | That's by design: they only run on recordings made after you turned them on. Run them by hand on older ones. |

## People and voices

| What you see | What to do |
|---|---|
| Nobody is recognised | Name the speaker in a few recordings with audio first, or use **Learn voices from speakers I've already named**. Check **Recognise people by voice** is on in Settings → People & voices. |
| Wrong person matched | Type the right name on the recording; that teaches it. If it keeps happening, raise `VOICE_THRESHOLD` (for example `0.7`). |
| Two people named the same | Pocket put both voices under one speaker label. Voice matching can't split them; type names by hand. |

## Phone uploads

| What you see | What to do |
|---|---|
| Shortcut: "connection lost" | A proxy sign-in (Pangolin, Authelia, Cloudflare Access) is blocking it. Let `/api/upload` through. Also check the proxy's upload size limit. |
| Shortcut: "Could not connect to the server" | Check the address opens in Safari on the phone and starts with `https://`. |
| Shortcut: "This token can't upload" | That's a Claude connector token. Create an **upload** token in Settings → Share from your phone. |
| Shortcut: "Method POST" error | In **Get Contents of URL**, set Method `POST`, Request Body `Form`, and a **File** field named `file`. |
| Nothing happens, no notification | Add **Get Dictionary Value** (`message`) and **Show Notification** to the Shortcut to see the reply, or use the one-tap setup. |
| "Unsupported file type" | The app shared something that isn't audio. Export or convert it to m4a or mp3. |
| "File is larger than 500 MB" | Raise `UPLOAD_MAX_MB`, and your proxy's limit (nginx `client_max_body_size`). |
| Stuck on **Not transcribed yet** | Read the error shown, check `GEMINI_API_KEY`, and tap **Try again**. |
| Android: not in the share sheet | Open it over https, **install** it (not a bookmark) and open it once. Reinstall after upgrades. |

## Share links

| What you see | What to do |
|---|---|
| The link shows a sign-in page | Your proxy's sign-in is in front. Let `/s/` through. |
| The link uses the wrong address | Set the public URL in Settings → Server, then create a new link. |
| "This link isn't available" | It expired, was turned off, or the recording is in Trash. |

## Claude connector

| What you see | What to do |
|---|---|
| "Couldn't register with the sign-in service" | Let `/mcp`, `/oauth/*` and `/.well-known/*` through your proxy's sign-in. |
| The connector URL shows a local address | Set the public URL in Settings → Server. Claude connects from the internet, over https on port 443. |
| It worked, then stopped | Check **Connected apps** in Settings → Claude connector; it may have been disconnected. Tap **Connect** in Claude again. |
| Claude Code: 401 | The token is wrong or revoked, or you sent an upload token. Create a connector token. |

## Email

| What you see | What to do |
|---|---|
| "The mail server refused" | Wrong username or password. For Gmail use an app password, not your normal password. |
| "Couldn't reach the mail server" | Check host and port (587 for STARTTLS, 465 for SSL/TLS) and that outgoing mail isn't blocked by your network. |
| No summary email | Check summary emails are on, your address is set, and the recording was made after you turned them on. If a template automation is set, the email waits for that summary. |
| Links in emails don't work | Set the public URL in Settings → Server. |

## Task and notes apps

| What you see | What to do |
|---|---|
| Notion: "Is it shared with your integration?" | Share the database with your integration (database **⋯ → Connections**). |
| Google Tasks: "Needs admin setup" | An admin adds a Google OAuth client in Settings → Google. |
| Google: "Access blocked" / "app not verified" | Add the user as a test user on your OAuth consent screen, or publish the app. |
| Google Keep with a Gmail account | Not possible: Google only offers the Keep API to Workspace accounts. |
| "Already in Todoist" | Nothing is sent twice. Delete the task in the app first if you want it again. |

## Updating

| What you see | What to do |
|---|---|
| Still on the old version | Check the image tag in your compose file, then `docker compose pull && docker compose up -d`. Settings → About shows the running version. |
| No update notice | Only admins see it, it's checked every 6 hours (**Check now** in Settings → About), and `UPDATE_CHECK=false` turns it off. |

## Still stuck?

Open an issue at [github.com/mstras/pocket-sync/issues](https://github.com/mstras/pocket-sync/issues) with the version (Settings → About), what you did, and the relevant log lines. Remove API keys and tokens before posting.
