# Data and privacy

## What is stored where

Everything lives in the folder you mount at `/data`:

```
data/
  state.db                       # database: users, settings, chats, people, tokens, links…
  users/<username>/
    recordings/2026/2026-11-27_Team-sync_ab12cd34/
      audio.m4a                  # original audio
      transcript.md              # Pocket's transcript (or Gemini's, for uploads)
      transcript.gemini.md       # Gemini transcript, if made
      summary.md                 # Pocket's summary
      summaries/                 # template summaries: <template>.md + index.json
      speakers.json              # speaker names
      speakers_meta.json         # how each name was given (you, voice, AI) and match score
      actions.json               # action items found by AI
      infographic.json
      recording.json             # Pocket's full API response
    deleted/                     # recordings deleted in the Pocket app (moved, never removed)
    trash/                       # recordings you deleted here, until TRASH_DAYS
  removed-users/                 # files of users an admin removed
  exports/<username>/            # bulk-export ZIPs, deleted after a day
```

Each recording is a folder of plain Markdown and JSON, so it stays readable without Pocket Library.

**In `state.db`:**

| What | Notes |
|---|---|
| Users | Usernames, scrypt password hashes, admin flag |
| Pocket connection | Each user's Pocket API key and webhook secret |
| Settings | Per user and server-wide, including the SMTP password and Google credentials |
| App connections | Tokens for Todoist, Linear, Notion and the others, and what has been sent |
| Ask | Chats and answers |
| Daily Highlights | Each day's digest |
| People and voiceprints | Names, notes, and voiceprints (numbers, not audio) |
| Templates | Your own summary templates |
| Tokens | Upload, connector and OAuth tokens, stored only as SHA-256 hashes |
| Share links | Tokens, what each shows, expiry and view counts |
| Archive, custom names, Trash records | |

Because `state.db` holds API keys and passwords, **keep the data folder private** and back it up somewhere safe. See [Installation → Backups](install.md#backups).

## What leaves your server

| Goes to | What | When |
|---|---|---|
| **Pocket** (`public.heypocketai.com`) | Your Pocket API key | Every sync, to download your own recordings |
| **Google Gemini** | Transcript and summary text; audio for Gemini transcripts and uploads | Only for features set to Gemini, under your API key's terms |
| **Ollama** | The same text | Only if you use Ollama; usually on your own network |
| **Your SMTP server** | Summary and Highlights emails | Only if you turn emails on |
| **Task and notes apps** | Action items, or a summary page | When you send, or with Send automatically |
| **Claude** | Search results and recordings Claude asks for | Only when you use the connector in a chat |
| **GitHub** (`api.github.com`) | An anonymous request for the latest version | Every 6 hours for admins, unless `UPDATE_CHECK=false` |
| **Anyone with a share link** | What you chose to share | Until it expires or you turn it off |

Nothing else is sent. There's no telemetry. **Voice recognition runs entirely on your server**; audio and voiceprints are never sent anywhere.

For the most privacy, use Ollama for every AI feature and don't make Gemini transcripts. Uploads from your phone need Gemini to be transcribed.

## Between users

- Each user sees only their own recordings, chats, summaries, people, links, app connections and tokens.
- Admins manage accounts and server settings, but the app doesn't show them other users' recordings. (Anyone with access to the server's files can read everything, of course.)
- Share links show one recording to anyone who has the link.

## Deleting things

| Action | What's removed |
|---|---|
| Delete a recording | Moves it to Trash; restorable for `TRASH_DAYS` (30) days |
| Delete forever / Empty Trash / after 30 days | Its folder, chats about it, share links, custom name, and voiceprints learned from it. A small record stays so it isn't downloaded from Pocket again. |
| Remove a person | Them and their voiceprints |
| Turn off a share link | The link stops working immediately |
| Revoke a token / Disconnect Claude | Stops working on the next request |
| Disconnect an app | Its saved token |
| Remove a user (admin) | Their account and database rows; files move to `data/removed-users/` for you to delete |

Recordings are never deleted from your **Pocket** account by Pocket Library; Pocket's API doesn't allow it.

## Security notes

- Passwords are hashed with scrypt. Sessions are signed cookies that stop working when the password changes.
- Sign-in attempts are rate-limited, and state-changing requests must be JSON, which blocks cross-site form posts.
- Pocket webhooks must carry a valid HMAC signature (unless `ALLOW_UNSIGNED_WEBHOOKS=true`, for testing only).
- Tokens in URLs (`?token=`) are removed from Pocket Library's access log.
- Share pages send `noindex` and `no-referrer`, and can only reach their own recording.
- Run it behind https. Everything that leaves your network (phones, webhooks, Claude) expects it.
