# pocket-sync

Mirrors your Pocket AI recordings to homeserv: audio, Pocket's transcript, summaries and action items, plus the raw JSON. It includes **Pocket Library**, a web page for browsing, searching and playing your recordings, which works on desktop and phone. It can also make a second transcript with Gemini.

![Desktop — transcript view](docs/mockups/desktop-transcript-light.png)

<p>
  <img src="docs/mockups/phone-library-light.png" width="250" alt="Phone — library">
  <img src="docs/mockups/phone-summary-light.png" width="250" alt="Phone — summary">
  <img src="docs/mockups/phone-transcript-dark.png" width="250" alt="Phone — transcript, dark mode">
</p>

All the screenshots are in [`docs/mockups/`](docs/mockups). They're taken from the real page running against sample data: desktop and phone, light and dark, plus the search results and login screens.

## Pocket Library (web page)

- **Library:** recordings grouped by day, with full-text search across titles, transcripts, summaries, speakers and tags (press `/` to jump to the search box). Filter pills for tags and speakers.
- **Recording view:** play the audio with ±15 s skips and 0.75–2× speed. The waveform is dimmed where nobody is talking. Then there are tabs:
  - **Summary:** Pocket's summary and action-item checklist.
  - **Transcript:** Pocket's transcript with speaker colours. Click any timestamp to jump there; the current line is highlighted and follows playback.
  - **Gemini:** the second transcript, when there is one. Its timestamps are clickable too.
- **Actions:** re-sync one recording from Pocket, run Gemini on it, download the audio, or check Pocket for new recordings.
- **Phone:** a full-screen list that opens into a recording view with the player pinned to the bottom. You can add it to your home screen and it opens like an app. Light and dark mode follow your system setting.
- **Login:** set `UI_PASSWORD`. Sessions last `SESSION_DAYS` (30 by default) in an HttpOnly cookie. If your reverse proxy already handles login (Authelia, Authentik and so on), you can leave `UI_PASSWORD` empty.

## Layout on disk

```
data/
  recordings/2026/2026-11-27_Team-sync_ab12cd34/
    audio.m4a             # original audio from Pocket's S3 link
    transcript.md         # Pocket's transcript, grouped by speaker, with timestamps
    transcript.gemini.md  # only when you run Gemini
    summary.md            # summaries + action-item checklist
    recording.json        # full API response
  deleted/                # recordings deleted in Pocket get moved here, never removed
  state.db
```

## Setup

1. `git clone https://github.com/mstras/pocket-sync /mnt/two/Containers/pocket-sync`, then `mkdir -p /mnt/two/Containers/pocket-sync/data`.
2. `cp .env.example .env`, then add `POCKET_API_KEY` (created in the Pocket app) and `UI_PASSWORD`.
3. Deploy the stack in Dockhand (or run `docker compose up -d --build`). On first start it backfills your whole history, then checks every 30 minutes.
4. Point your reverse proxy at port 8095, e.g. `https://pocket.strasserco.com`.
5. Optional, for near-instant sync: in Pocket's integrations screen, add the webhook `https://pocket.strasserco.com/webhook`. Subscribe to `summary.completed`, `transcript.edited`, `speakers.labeled` and `recording.deleted`, and put the signing secret it shows you into `POCKET_WEBHOOK_SECRET`. Unsigned or wrongly signed deliveries are rejected.

## Endpoints

| Endpoint | Auth | Purpose |
|---|---|---|
| `GET /` | session | Pocket Library web page |
| `GET /api/recordings` | session | List and search (`q`, `tag`, `speaker`, `date_from`, `date_to`) |
| `GET /api/recordings/{id}` | session | Detail: transcript segments, summary, Gemini transcript |
| `GET /api/recordings/{id}/audio` | session | Audio stream (supports seeking) |
| `POST /api/recordings/{id}/sync` | session | Re-sync one recording from Pocket |
| `POST /api/recordings/{id}/gemini` | session | Run Gemini on one recording |
| `POST /webhook` | HMAC | Pocket webhook receiver (duplicate deliveries ignored) |
| `POST /sync[?full=true]` | session or `Bearer $ADMIN_TOKEN` | Re-check the last 7 days, or the whole history |
| `GET /healthz` | none | Status and recording count |

## Gemini re-transcription

Set `GEMINI_API_KEY` to get the **Gemini** button on each recording. Set `TRANSCRIBE_WITH=gemini` as well to run it automatically on every new recording. Audio is uploaded to the Gemini Files API, transcribed with speaker labels, then deleted from Gemini. Pocket's own transcript is always kept, so you can compare the two. `GEMINI_MODEL` can be any current Gemini model that accepts audio.

## Speakr (optional)

Not needed. If you want it anyway, mount Speakr's auto-process folder into this container as `/inbox` and set `INBOX_DIR=/inbox`. Every newly downloaded audio file is then copied there.

## Notes

- Some details aren't in Pocket's docs: the audio format, the timestamp units, and the shape of the summary data. The code handles the likely variants and always writes the raw `recording.json`. If a summary comes out empty for real recordings, send me one `recording.json` and I'll adjust the parser.
- Changing a title in Pocket renames the local folder on the next sync.
- If an audio file goes missing on disk, the next poll downloads it again.
