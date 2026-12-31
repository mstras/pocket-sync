# Changelog

## v1.6.5 — 2026-12-30

### Fixed
- **Garbled Gemini transcripts.** Some uploads came back as one long block under a single speaker, for example `- Speaker 1: "…" - Speaker 2: "…"`, sometimes with Gemini's own notes in it ("en-US Female (Speaker 1)", "Long silence / rustling") or even its working ("The user wants a verbatim transcription… Audio timeline…").
  - Gemini is now asked for structured output: a list of turns, each with a speaker, a start time and what was said. It can't come back as notes or a list.
  - If an answer is still unusable, it asks once more. As a last resort it cleans up the answer: turns that were run together are split, and notes and commentary are dropped.
  - Very long recordings that hit Gemini's output limit keep every complete turn instead of failing.
  - The same fix applies to **Gemini transcript** on Pocket recordings. Use **Re-run Gemini** on any that came out wrong.
- **Uploads that already came back garbled are transcribed again automatically** once, when you update. Speaker names you set are kept where the labels still match.

## v1.6.4 — 2026-12-29

### Added
- **Uploads get a title like Pocket's.** Once an upload is transcribed, it's named from what was said, in a few words (for example "Kitchen Renovation Timeline and Costs"), instead of after its file. Choose how in **Settings → Summaries → Name uploaded recordings**:
  - **Write a title, like Pocket** (default)
  - **Only for made-up file names**: now also catches iPhone Voice Memos' place-and-time names, such as "Cal Kitchen, Dec 27, 2026 at 4:56 PM" or "249 Broad St"
  - **Keep the file name**
- A title you type when uploading is always kept, and the file name stays searchable.
- **Write titles for earlier uploads** (Settings → Summaries) names uploads that still carry their file name. Names you typed or changed are left alone.
- **✨ Suggest** in the rename box writes a Pocket-style title for any recording, Pocket's or uploaded. It fills the box for you to keep or edit; nothing is saved until you tap Save.

## v1.6.3 — 2026-12-29

### Changed
- **Uploads keep their original recording date.** A recording shared from your phone or uploaded from your computer was dated the day you uploaded it. Now Pocket Library uses, in order:
  1. a date sent with the upload (`recorded_at`);
  2. the date stored in the file: iPhone Voice Memos and most recorder apps (MP4 creation time), WAV broadcast dates, ID3 and Vorbis date tags;
  3. a date in the file name, such as `WhatsApp Ptt 2026-12-14 at 10.02.11`, `AUD-20261214-WA0003` or `Recording_20261214_100211`, read in your time zone;
  4. the file's last-modified time, for files uploaded from a computer;
  5. otherwise, the time of upload.
- The upload message, including the iPhone Shortcut's notification, says when the date came from the file, for example "Dated Nov 3, 2026 9:25 AM from the file."
- **Earlier uploads are re-dated once** when you update, from their stored audio or original file name. Uploads with no date in them are left as they are.
- Recordings made with the in-browser recorder are dated when you pressed record, not when the upload finished.
- The API returns `recording_at` and `date_source` for each upload, and accepts an optional `file_modified`.

## v1.6.2 — 2026-12-27

### Fixed
- **New upload token couldn't be copied.** After **Create upload token** in Settings → Share from your phone, the token was shown inside the collapsed "Build the Shortcut yourself instead" section, and its text was cut off, so on a phone you couldn't see or select it.
  - The new token now appears right below the **Create upload token** button, and the page scrolls to it.
  - It shows both the **Shortcut URL** (for the iPhone Shortcut) and the **token on its own** (for an `Authorization: Bearer` header, such as HTTP Shortcuts on Android).
  - Each is in a full, selectable box with a **Copy** button. If the phone refuses the copy, the text is selected so you can tap and hold to copy it.
- The same copy box is used for the iPhone one-tap setup and for new Claude connector tokens.

## v1.6.1 — 2026-12-23

### Added
- **Merge known voices:** In **Settings → People & voices**, use **Merge into…** (`POST /api/people/merge`) to combine duplicate people and transfer their voiceprints, notes, and speaker labels across existing recordings.

## v1.6.0 — 2026-12-23

### Added
- **Multi-provider AI.** Use **OpenAI** (including Whisper / `gpt-4o-mini-transcribe` audio transcription), **Anthropic Claude**, or any **OpenAI-compatible endpoint** (OpenRouter, Groq, LM Studio, vLLM, LiteLLM) alongside Gemini and Ollama — configurable per feature in Settings → AI, including masked API key management in the UI.
- **Interactive Action Items & cross-library Tasks view.** Click checkboxes to mark tasks done/open, add your own action items, or remove items (persisted across syncs). New top-level **Tasks** view shows open and completed action items across every recording, filterable by owner and keyword.
- **SQLite FTS5 + Hybrid Semantic Search.** Replaced full-library BM25 disk rebuilds with incremental SQLite FTS5 indexing, highlighted sidebar search snippets, and optional semantic vector embeddings fused with Reciprocal Rank Fusion (RRF).
- **People Directory & AI Meeting Prep.** Dedicated **People** view with per-person dossiers (recordings, total speaking time, voiceprints, open action items) and one-click AI **Meeting Prep** briefings with inline citations.
- **Pinning, local tags & private notes.** Pin recordings to the top of your library, add/remove custom local tags, and write searchable private notes — all stored separately so Pocket syncs never overwrite them.
- **Transcript corrections & per-segment speaker reassignment.** Hover any transcript segment to fix misheard words or reassign a single mis-diarized segment to another speaker (saved in `edits.json` and reflected across exports, shares, search, and MCP).
- **Obsidian / Markdown Vault sync.** Set `OBSIDIAN_DIR` (or Settings → Server) to export clean YAML-frontmatter Markdown notes automatically or on demand.
- **Outgoing webhooks.** POST signed JSON payloads (`X-PocketLibrary-Signature`) on `recording.synced`, `summary.created`, and `highlights.created` to n8n, Home Assistant, Slack/Discord bridges, or ntfy.
- **Calendar matching (.ics).** Connect read-only iCalendar feeds to match recording timestamps to meeting titles and feed attendee names into speaker identification hints.
- **In-browser quick recorder & upload compression.** Record voice memos directly from the web app / PWA via `MediaRecorder`, with optional server-side Opus `.ogg` compression (`COMPRESS_UPLOADS=true`) via PyAV.
- **Expanded MCP connector (Claude & ChatGPT).** Added `list_people`, `get_person_history`, and `get_recording_notes` tools, MCP prompts (`meeting_prep`, `weekly_recap`, `open_commitments`), and ChatGPT OAuth 2.1 MCP Connector instructions.
- **Automated `pytest` suite** in CI covering security, FTS5 search, OAuth 2.1 PKCE, interactive tasks, metadata/edits, multi-provider AI, webhooks, ICS parsing, and vault export.

### Fixed & Hardened
- **Security:** Validated template IDs in `DELETE /api/recordings/{id}/summaries/{tid}` to prevent path traversal; used constant-time comparison for `ADMIN_TOKEN`; wrapped `/webhook` JSON parsing to return `400` on malformed payloads; rate-limited `/oauth/register` and pruned stale unregistered OAuth clients; verified the bundled ONNX voice model SHA-256 checksum during `docker build`.
- **Keyboard shortcuts:** Ignored global `Space` and `/` shortcuts while typing inside `<textarea>`, `<select>`, or `contenteditable` fields.
- **SQLite reliability:** Enabled `WAL` journal mode and `15s` `busy_timeout`; bounded in-memory lock/rate-limit dicts; fixed Daily Highlights scheduler failure trap so transient failures retry cleanly.
- **Cleanup & propagation:** Restoring from Trash now preserves `gemini_done`; deleting a user or receiving `recording.deleted` cleans up all related database tables; renaming or merging a person propagates the new name across existing recordings' `speakers.json`.
- **Performance:** Cached audio waveform bars per recording instead of scanning transcript segments on every `timeupdate`.

## v1.5.8 — 2026-12-19

### Added
- **Rename a recording.** Tap the title, or the pencil next to it, to give a recording your own name. Enter or clicking away saves; Esc cancels.
- Your name is stored separately from Pocket's, so a sync or **Re-sync** never overwrites it. **Use Pocket's name** (or the original name, for uploads) puts the original back.
- The new name is used everywhere: the library list, search, Trash, share pages, emails, exports and the Claude connector. Searching for the original name still finds the recording.
- API: `PUT /api/recordings/{id}/title`.

## v1.5.7 — 2026-12-17

### Fixed
- **Claude couldn't connect** ("Couldn't register with the sign-in service"). Claude's apps sign in to connectors with OAuth, which Pocket Library didn't offer.

### Added
- **OAuth sign-in for the Claude connector.** Add the connector URL in the Claude app or claude.ai and tap **Connect**. Claude registers itself, a Pocket Library page asks you to sign in and **Allow** read-only access, and Claude renews its own sign-in. Includes discovery (RFC 9728 and 8414), dynamic client registration (RFC 7591), PKCE (S256 only) and refresh-token rotation.
- **Connected apps** in Settings → Claude connector, each with **Disconnect**. Fixed tokens for Claude Code and Claude Desktop config are still there, under their own heading.
- Signing in now returns you to the page that sent you there.

## v1.5.6 — 2026-12-16

### Added
- **People and voice recognition.** Naming a speaker adds them to your People list and saves a voiceprint from the recording's audio. New recordings are compared against the voices you know, so people are named even when nobody says their name. Runs on the server's CPU with a small speaker-recognition model (CAM++); nothing leaves the server.
- **People as AI hints.** The AI gets your People list (with your notes) when naming speakers, so it uses the right spellings and tells people apart better.
- **How each speaker was named** is shown on the speaker chips: **VOICE 92%** or **AI**. Names you type are never changed; correcting a match teaches the voice.
- **Settings → People & voices:** add notes, rename or merge people, forget a voice, remove a person, turn voice recognition off for yourself, and learn voices from speakers you've already named.
- Speaker name boxes suggest people you already know.
- New `.env` settings: `VOICE_ID` (default `true`) and `VOICE_THRESHOLD` (default `0.65`).

### Changed
- **Name with AI** is now **Identify speakers** (voices first, then the AI).
- The image is about 90 MB larger (voice model and audio libraries).

## v1.5.5 — 2026-12-16

### Fixed
- Swiping a recording left showed “undefined Delete” instead of a trash icon and “Delete”.

## v1.5.4 — 2026-12-16

### Added
- **Share links.** **Share** on a recording makes a read-only page that anyone with the link can open without signing in. Choose what it shows (summary, action items, transcript, audio) and how long it works (1 day, 7 days, 30 days, no expiry). Clicking a time in the transcript plays the audio from there; the page has light and dark modes.
- **Settings → Shared links** lists every link with its view count; turn one off any time. Links stop working while a recording is in Trash and are removed when it's deleted for good.
- **Swipe to archive or delete**, like Gmail. On a phone or tablet, swipe a recording in the list right to archive it or left to delete it (to Trash). The colour and icon show what will happen; a short swipe springs back, and every swipe can be undone.
- **Swipe actions** in Settings → Account: choose Archive, Delete or Nothing for each direction.
- **Archive.** Archived recordings leave the library list but keep everything, still turn up in search (marked ARCHIVED), and are still used by Ask, Highlights, exports and the Claude connector.
- **Archived view**, opened from **Archived · N** at the bottom of the list. Swiping right there, or **Move to library**, brings a recording back.
- **Archive button** on each recording, and **Archive / Move to library** in Select mode.
- API: `/api/recordings/{id}/shares`, `/api/shares`; public pages at `/s/{token}`.
- API: `POST /api/recordings/{id}/archive`, `DELETE /api/recordings/{id}/archive`, `POST /api/recordings/archive`, `GET /api/recordings?archived=1`.

### Changed
- Undoing a delete on a phone keeps you on the list instead of opening the recording.
- Deleting an archived recording and restoring it from Trash brings it back to the library.

## v1.5.3 — 2026-12-15

### Changed
- **Settings is split into pages** instead of one long list: Account, Summaries, Email & highlights, Task & notes apps, Share from your phone and Claude connector, plus Users, AI, Server and Google for admins, and About. On desktop there's a menu on the left; on a phone it opens to a menu with a back button on each page.
- Each part of Settings is a card, and "Email server" is now **Server** (it also holds the public address).

### Added
- **Version and update check.** Settings → **About** shows the installed version. Admins also see when a newer release is on GitHub, with its release notes and a **Check now** button; a dot on the avatar and on About flags it. The check runs at most every six hours, sends nothing about your server, and can be turned off with `UPDATE_CHECK=false`.
- `GET /api/version`.
- **Set up on this iPhone.** Settings → Share from your phone has a one-tap button: it makes your personal Shortcut URL, copies it and opens the ready-made Shortcut, so setup is paste and **Add Shortcut**. Building the Shortcut by hand is still there under “Build the Shortcut yourself instead”.
- Settings pages can be linked directly, for example `/#settings/phone`.
- **Clear errors in the iPhone notification.** When an upload fails (Shortcut set to GET, no file attached, wrong token, wrong file type), the Shortcut's notification now says why instead of being empty.

## v1.5.2 — 2026-12-15

### Fixed
- Release image builds now also run for tags written `V1.2.3` (capital V).
- **iPhone Shortcut: “connection lost”.** When an upload is refused (wrong token, or no token), Pocket Library now reads the whole file before answering, so the Shortcut shows the reason instead of “connection lost”.

### Changed
- **Simpler Shortcut.** Creating an upload token now gives a **Shortcut URL** with the token in it, so the Shortcut is one action: paste the URL. The `Authorization: Bearer` header still works, and a header without `Bearer ` is accepted too. Tokens in URLs are hidden from the logs.
- **Behind Pangolin, Authelia or Cloudflare Access:** new README section and Settings note on letting `/api/upload`, `/mcp` and `/webhook` through the proxy's sign-in, which otherwise causes “connection lost”.

## v1.5.1 — 2026-12-15

### Fixed
- **Back to Library on phones.** In the installed app (and in a phone browser), going back from a recording to the library now works. It used to bounce straight back to the recording.
- **‹ Library when there's no earlier page.** When the app opens directly on a recording (from the share sheet or a link), ‹ Library, and the same button in Ask, Highlights and Trash, now goes to the library instead of doing nothing.

## v1.5.0 — 2026-12-14

### Added
- **Send recordings from your phone.** Share audio from any app to Pocket Library:
  - **Android:** install Pocket Library from Chrome (Add to Home screen) and it appears in the share sheet.
  - **iPhone:** a Shortcut that appears in the share sheet, with steps and an upload token in Settings → Share from your phone.
  - **Web:** an upload button next to sync, and drag-and-drop.
- **Automatic transcription of uploads with Gemini**, with speakers told apart and timestamps. Only recordings without a transcript are transcribed; Pocket recordings are never sent.
- Uploads get everything else too: summaries, Ask, speaker names, action items, infographics, exports, your automations and the Claude connector. They're tagged **Uploaded** and stay on your server.
- A **Transcribing…** banner while Gemini works, and **Try again** if it fails. Pending uploads resume after a restart.
- Generic file names ("New Recording 14", WhatsApp voice notes) get an AI-written title from the transcript.
- The same file shared twice is kept once.
- **Upload tokens**: can only add recordings. Claude connector tokens can't upload, and upload tokens can't read the library.
- **Step-by-step phone guides** in the README: the iPhone Shortcut (ready-made link or build it yourself), Android install, Android with HTTP Shortcuts, and troubleshooting. Admins can set `IOS_SHORTCUT_URL` to show a **Get the Shortcut** button in Settings.
- API: `POST /api/upload`, `POST /share-target`, `POST /api/recordings/{id}/transcribe`. New `.env` setting: `UPLOAD_MAX_MB` (default 500).

### Changed
- Re-sync from Pocket and the Gemini transcript button are hidden for uploads.
- Refreshing a recording no longer restarts audio that's playing.

## v1.4.0 — 2026-12-09

### Added
- **Delete recordings.** A trash icon on each recording's page, and a **Delete** button in Select mode for several at once. Each delete shows an **Undo** message.
- **Trash.** Deleted recordings stay in Trash for 30 days (`TRASH_DAYS`), with **Restore**, **Delete forever** and **Empty Trash**. A link at the bottom of the library shows how many are in it.
- Deleting only affects your server; the recording stays in your Pocket account. Deleted recordings are never downloaded again by sync or webhooks, unless you choose **Sync again from Pocket** in Trash.
- Restoring keeps summaries, speaker names, action items and infographics. Deleting for good also removes that recording's chats and sent-item history.
- API: `DELETE /api/recordings/{id}`, `POST /api/recordings/delete`, and `/api/trash` endpoints.

### Changed
- Dates more than a month old show as a date instead of "N d ago".

## v1.3.1 — 2026-12-09

### Fixed
- **Summaries and other AI features failed at once with `Gemini error: 503 UNAVAILABLE … high demand`.** Pocket Library now retries temporary Gemini errors (503, 429, 500, 502, 504 and timeouts) with increasing waits. If the model stays busy, it tries fallback models (default `gemini-3.5-flash-lite`), then your Ollama if one is configured. The progress line shows each retry.
- Gemini transcripts get the same retries and fallbacks.
- When everything is still busy, the error explains that it's temporary and what an admin can change, instead of showing Google's raw error.
- Real errors, such as an invalid API key, are still reported straight away and aren't retried.

### Added
- Settings → AI (admin): **fallback models** and **use Ollama if Gemini stays busy**. New optional `.env` settings: `GEMINI_FALLBACK_MODELS`, `GEMINI_RETRIES`, `FALLBACK_TO_OLLAMA`.
- **Test Gemini** now says when the key and model are fine but Gemini is just overloaded.

## v1.3.0 — 2026-12-06

### Added
- **Claude connector:** Pocket Library is now a read-only MCP server at `/mcp` (Streamable HTTP, built on the official `mcp` SDK). Add it to Claude as a custom connector and ask about your recordings in any chat.
- Seven read-only tools: `search_recordings`, `list_recordings`, `get_recording`, `get_transcript`, `get_action_items`, `get_daily_highlights` and `library_overview`. Results link back into Pocket Library.
- **Personal access tokens** under Settings → Claude connector: create, see when each was last used, and revoke. Each token only sees its owner's library. Tokens are stored hashed and shown only once.

## v1.2.0 — 2026-12-06

Pocket's Pro features, self-hosted. Every AI feature runs on Gemini or your own Ollama, chosen per feature in Settings → AI.

### Added
- **Ask Pocket:** chat about one recording or your whole library, with citations that jump to the exact moment. Unlimited.
- **Deep Research:** plans several searches across your recordings and writes a cited report with findings, a timeline and open questions.
- **Infographics:** a one-page visual summary of any recording or research report, printable or saveable as PDF.
- **90 built-in summary templates** in 12 categories, plus your own custom templates. Summaries are kept forever and are searchable.
- **Automatic speaker names** from the conversation, plus naming speakers by hand from the transcript.
- **Action items:** Pocket's list plus items found by AI, with send-to-app buttons and a label showing where each was sent.
- **Task and notes apps:** Todoist, Google Tasks (OAuth), Linear, Asana, ClickUp, Notion and Google Keep (Workspace only). Send by hand or automatically; nothing is sent twice.
- **Emailed summaries** of new recordings and **Daily Highlights** at your chosen hour, through your own SMTP server.
- **Exports:** PDF, Word, Markdown, text, SRT/VTT subtitles, raw JSON and audio, plus bulk ZIP export of any selection. No branding.
- **Automations** for new recordings: speaker names, a summary template, a Gemini transcript, sending to apps, email. They only run on recordings made after they're switched on.
- New Library / Ask / Highlights navigation, and Settings sections for summaries, email, apps and templates; admins also get AI, email server and Google.

### Changed
- The Docker image now includes DejaVu fonts, so PDFs handle accents, symbols and non-Latin names.
- Screenshots and README rewritten for the new features.

### Not possible
- Live transcription while recording: that happens on Pocket's device and app.

## v1.1.0 — 2026-12-06

### Changed
- New Pocket Library logo: a record button inside a ring, on a dark tile. It's used in the app header, on the sign-in page, as the browser tab icon and at the top of the README.
- Proper home-screen icons: a PNG `apple-touch-icon` for iPhone and iPad (iOS doesn't use SVG there), 192/512 px PNGs and a maskable 512 px icon for Android, and a 32 px PNG favicon for older browsers. `/favicon.ico` now answers too.
- Screenshots in `docs/mockups/` updated with the new logo.

## v1.0.2 — 2026-12-06

### Fixed
- **The container crashed on start with `PermissionError: [Errno 13] Permission denied: '/data/users'`** when the data folder was created by Docker (root-owned) or owned by another user. The image now starts as root, creates the data folder if needed, gives it to `PUID:PGID` (default `1000:1000`), then runs the app as that user. It only changes files with the wrong owner, so restarts stay fast.
- If the folder still can't be written (e.g. an NFS share that refuses ownership changes, or a `user:` line in the compose file), the container now exits with a clear message saying what to change, instead of a Python traceback.

### Changed
- `docker-compose.yml` drops the `user:` line. Use `PUID`/`PGID` in `.env` instead.

### Build
- CI now runs the built image against a root-owned data folder and checks that it starts, that sign-in works and that the files end up owned by 1000.

## v1.0.1 — 2026-12-06

### Fixed
- The container crashed on start with `Form data requires "python-multipart" to be installed`. The package is now in `requirements.txt`.

### Build
- CI now installs only `requirements.txt` and imports the app before building the image, so a missing dependency fails the build.

## v1.0.0 — 2026-11-28

First release.

### Sync
- Mirrors Pocket AI recordings to local disk: audio, Pocket's transcript, summaries and action items, and the raw `recording.json`.
- Pocket webhooks (HMAC-SHA256 verified, duplicate deliveries ignored) for near-instant sync, plus a 30-minute poll as a safety net. Each user's first sync backfills their full history.
- Recordings deleted in Pocket are moved to `deleted/`, never removed. A title change in Pocket renames the local folder. A missing audio file is downloaded again on the next poll.
- Optional Gemini re-transcription (automatic or per recording) and an optional inbox folder for Speakr.

### Pocket Library web page
- Responsive library with full-text search, tag and speaker filters, and day grouping.
- Recording view with an audio player (skip, speed, seeking) and a transcript you can click to jump in the audio, which highlights and follows along during playback. Summary and Gemini tabs.
- Phone layout with a full-screen recording view, a pinned player, and add-to-home-screen support. Light and dark mode.

### Multiple users
- Username and password accounts (scrypt) with signed sessions; changing a password signs out other devices.
- Each user connects their own Pocket API key and webhook secret and sees only their own library.
- One `/webhook` URL for everyone; the signature identifies the user.
- Admin Users page: add, reset password, make or remove admin, remove (files kept in `removed-users/`).
- Automatic migration of a single-user install into the first admin.

### Deployment
- Docker image published to `ghcr.io/mstras/pocket-sync` (amd64 + arm64) by GitHub Actions on every version tag.
- Released under the MIT license.
