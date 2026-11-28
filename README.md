# pocket-sync

Mirrors your Pocket AI recordings to homeserv: audio, Pocket's transcript, summaries and action items, plus the raw JSON. It can also make a second transcript with Gemini.

## Layout on disk

```
data/
  recordings/2026/2026-11-27_Team-sync_ab12cd34/
    audio.m4a             # original audio from Pocket's S3 link
    transcript.md         # Pocket's transcript, grouped by speaker, with timestamps
    transcript.gemini.md  # only when TRANSCRIBE_WITH=gemini
    summary.md            # summaries + action-item checklist
    recording.json        # full API response
  deleted/                # recordings deleted in Pocket get moved here, never removed
  state.db
```

## Setup

1. `mkdir -p /mnt/two/Containers/pocket-sync/data` and copy this folder to `/mnt/two/Containers/pocket-sync/`.
2. `cp .env.example .env`, then add `POCKET_API_KEY` (created in the Pocket app).
3. Deploy the stack in Dockhand (or run `docker compose up -d --build`). On first start it backfills your whole history, then checks every 30 minutes.
4. Optional, for near-instant sync: expose **only `/webhook`** through your reverse proxy (e.g. `https://pocket-sync.strasserco.com/webhook`, routed to port 8095). Add it as a webhook in Pocket's integrations screen, subscribe to `summary.completed`, `transcript.edited`, `speakers.labeled` and `recording.deleted`, and put the signing secret it shows you into `POCKET_WEBHOOK_SECRET`. Unsigned or wrongly signed deliveries are rejected.

## Endpoints

| Endpoint | Purpose |
|---|---|
| `POST /webhook` | Pocket webhook receiver (HMAC-SHA256 verified, duplicate deliveries ignored) |
| `POST /sync` / `POST /sync?full=true` | Re-check the last 7 days / the whole history (needs `Authorization: Bearer $ADMIN_TOKEN`) |
| `POST /sync/{recording_id}` | Force a re-sync of one recording (needs the admin token) |
| `GET /healthz` | Status and recording count |

## Gemini re-transcription

Set `TRANSCRIBE_WITH=gemini` and `GEMINI_API_KEY`. Each recording that has audio gets uploaded to the Gemini Files API once (and deleted from it afterwards) and transcribed with speaker labels into `transcript.gemini.md`. Pocket's transcript is still kept, so you can compare the two. `GEMINI_MODEL` can be any current Gemini model that accepts audio.

## Speakr (optional, later)

Not needed. If you want it, mount Speakr's auto-process folder into this container as `/inbox` and set `INBOX_DIR=/inbox`. Every newly downloaded audio file is then copied there.

## Notes

- Some details aren't in Pocket's docs: the audio format, the timestamp units, and the shape of the summary data. The code handles the likely variants and always writes the raw `recording.json`. If `summary.md` comes out empty for real recordings, send me one `recording.json` and I'll adjust the parser.
- Changing a title in Pocket renames the local folder on the next sync.
