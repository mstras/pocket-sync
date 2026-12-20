# Installation

pocket-sync runs as a single Docker container. It needs a folder for its data and, for most features, an https address through a reverse proxy.

## Requirements

- **Docker** with Docker Compose (or Portainer, Dockge, Dockhand or similar). Images are built for **amd64** and **arm64** (including Raspberry Pi 4/5).
- About **1 GB of RAM** and a few GB of disk, plus room for your audio (roughly 0.5–1 MB per minute of recording).
- A **Pocket API key** for each person who will use it (created in the Pocket app).
- Optional but recommended:
  - A **reverse proxy with https** (Caddy, nginx, Traefik, Nginx Proxy Manager, Pangolin, Cloudflare Tunnel…). Needed for the webhook, phones, share links and the Claude connector.
  - A **Gemini API key** ([Google AI Studio](https://aistudio.google.com/apikey)) for AI features and transcribing uploads, and/or a local **Ollama** server.
  - An **SMTP server** for emails.

No GPU is needed. Voice recognition runs on the CPU.

## Quick start

1. Make a folder for the stack and its data:
   ```bash
   mkdir -p ~/pocket-sync/data && cd ~/pocket-sync
   ```
2. Download the compose file and the example settings:
   ```bash
   curl -LO https://raw.githubusercontent.com/mstras/pocket-sync/main/docker-compose.yml
   curl -L -o .env https://raw.githubusercontent.com/mstras/pocket-sync/main/.env.example
   ```
3. Edit `.env`. At minimum set:
   ```ini
   ADMIN_USERNAME=admin
   UI_PASSWORD=choose-a-strong-password
   ```
   Add `GEMINI_API_KEY` for AI features. Everything else can wait; see [Configuration](configuration.md).
4. Start it:
   ```bash
   docker compose up -d
   docker compose logs -f   # optional: watch it start
   ```
5. Open `http://<server-ip>:8095` and sign in with the admin account.

If you left `UI_PASSWORD` empty, a random password is printed in the logs on first start (`docker compose logs pocket-sync | grep -i password`).

### The compose file

```yaml
services:
  pocket-sync:
    image: ghcr.io/mstras/pocket-sync:latest   # or pin a version, e.g. 1.5.8
    container_name: pocket-sync
    restart: unless-stopped
    env_file: .env
    ports:
      - "8095:8080"          # web app, webhook, API
    volumes:
      - ./data:/data         # everything pocket-sync stores
```

- **Pin a version** (for example `1.5.8`) if you want to choose when to upgrade; use `latest` to always get the newest release.
- **Don't add a `user:` line.** The container fixes the data folder's ownership itself (see [File ownership](#file-ownership-puid--pgid)).
- To build from source, clone the repo and replace `image:` with `build: .`.

## Put it behind https

Pocket's webhook, phones (share sheet and installed app), share links and the Claude connector all need Pocket Library on a public **https** address on the standard port 443. Point your reverse proxy at port 8095 on the server.

**Caddy**
```
pocket.example.com {
    reverse_proxy 192.168.1.10:8095
}
```

**nginx**
```nginx
server {
    listen 443 ssl http2;
    server_name pocket.example.com;
    # ssl_certificate ... ;
    client_max_body_size 500m;          # uploads from your phone
    location / {
        proxy_pass http://192.168.1.10:8095;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_read_timeout 300s;        # long AI jobs and big uploads
    }
}
```

**Traefik** (labels on the service)
```yaml
    labels:
      - traefik.enable=true
      - traefik.http.routers.pocket.rule=Host(`pocket.example.com`)
      - traefik.http.routers.pocket.entrypoints=websecure
      - traefik.http.routers.pocket.tls.certresolver=letsencrypt
      - traefik.http.services.pocket.loadbalancer.server.port=8080
```

Then, in Pocket Library, open **Settings → Server** *(admin)* and set the **public address** to `https://pocket.example.com`. It's used in emails, share links, the Claude connector and phone setup.

### If your proxy has its own sign-in (Pangolin, Authelia, Authentik, Cloudflare Access)

Pocket Library has its own sign-in, so you can keep the proxy's sign-in on the app itself. Some paths are called by machines that can't sign in to your proxy, though: Pocket's servers, your iPhone Shortcut, Claude's servers, and people opening a share link. Let these paths through **without** the proxy's sign-in. Pocket Library checks its own signatures and tokens on every one of them.

| Path | Used by |
|---|---|
| `/webhook` | Pocket's webhook (instant sync) |
| `/api/upload` | iPhone Shortcut, HTTP Shortcuts on Android |
| `/s/*` | Share links |
| `/mcp`, `/oauth/*`, `/.well-known/*` | Claude connector |

**Pangolin:** open the resource → **Rules**, turn rules on, and add one rule per path: action **Bypass Auth**, match **Path**, value `/webhook`, `/api/upload`, `/s/*`, `/mcp`, `/oauth/*`, `/.well-known/*`.

## Sign in and create users

1. Sign in with the admin account from `.env`.
2. Add the other people under **Settings → Users** *(admin)*: a username and a starting password. Each person signs in and can change their password under **Settings → Account**.

Each person gets a separate library and connects their own Pocket account. See [Users and administration](admin.md).

## Connect your Pocket account

Each person does this for their own account:

1. In the **Pocket app**, create an **API key** (it starts with `pk_`).
2. In Pocket Library, open **Settings → Account → Pocket connection**, paste the key and press **Save**.

pocket-sync checks the key with Pocket, then copies your history in the background: audio, transcript, summary, action items and the raw data for every recording. New recordings are picked up every 30 minutes (`POLL_INTERVAL_MINUTES`), or within seconds with a webhook.

You can also put the admin's key in `.env` as `POCKET_API_KEY` so it's connected on first start.

## Instant sync with a webhook (optional)

1. In the Pocket app's **integrations** screen, create a webhook with the URL `https://pocket.example.com/webhook`. **Settings → Account → Pocket connection** shows the exact URL with a **Copy** button.
2. **Copy the signing secret right away.** Pocket shows it only once. If you missed it, rotate the secret (or delete and recreate the webhook).
3. If Pocket lets you choose events, pick at least `summary.completed`, `transcript.edited`, `speakers.labeled` and `recording.deleted` (`transcription.completed` helps too).
4. Paste the secret into **Webhook signing secret** in Settings and press **Save**.

Everyone uses the same webhook URL. Each person's secret identifies whose recording a delivery belongs to, and deliveries with a wrong signature are rejected.

## File ownership (PUID / PGID)

The container starts as root just long enough to create `/data` and give it to `PUID:PGID` (default `1000:1000`), then runs the app as that user. You don't need to `chown` anything on the host.

- To own the files as a different user, set `PUID` and `PGID` in `.env` (find yours with `id -u` and `id -g`).
- If the data folder is on an NFS or SMB share that refuses ownership changes, set `PUID`/`PGID` to the share's owner.

## Updating

1. Check what's new: **Settings → About** shows your version and, for admins, whether a newer release is out, with its release notes. They're also in the [changelog](../CHANGELOG.md).
2. If you pin a version, change the tag in `docker-compose.yml` (for example `1.5.8` → `1.6.0`).
3. Pull and restart:
   ```bash
   docker compose pull && docker compose up -d
   ```

Your data folder is kept. Database changes are applied automatically on start.

| Image tag | Points to |
|---|---|
| `1.5.8` | exactly that release |
| `1.5`, `1` | the newest release in that series |
| `latest` | the newest release |
| `edge` | the latest commit on `main` (may be unstable) |

## Backups

Everything lives in the data folder: recordings, `state.db` (users, settings, chats, tokens, voiceprints) and exports. To back up:

```bash
docker compose stop
tar czf pocket-sync-backup-$(date +%F).tgz data
docker compose start
```

Restoring is the reverse: stop the container, put the `data` folder back, start it.

Back up the **whole** folder. Pocket recordings could be downloaded again from Pocket, but uploads, Gemini transcripts, template summaries, speaker names and action items live only in the recording folders, and users, settings, chats, people, custom names and tokens live only in `state.db`.

`state.db` contains API keys and tokens, so keep backups private.

## Uninstalling

```bash
docker compose down
rm -rf ~/pocket-sync      # deletes all recordings and settings on this server
```

Nothing in your Pocket account is affected. Remove the webhook in the Pocket app, any connector in Claude, and any app tokens you created for Todoist and so on.

## Moving from the old single-user version

Nothing to do by hand. On first start, the admin account is created from `ADMIN_USERNAME`, `UI_PASSWORD`, `POCKET_API_KEY` and `POCKET_WEBHOOK_SECRET`, and existing `data/recordings` and `data/deleted` folders move into `data/users/<admin>/`.
