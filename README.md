<p align="center"><img src="docs/logo.svg" width="96" height="96" alt="Pocket Library logo"></p>

<h1 align="center">pocket-sync</h1>

![version](https://img.shields.io/github/v/release/mstras/pocket-sync?label=version) ![image](https://img.shields.io/badge/image-ghcr.io%2Fmstras%2Fpocket--sync-blue) ![license](https://img.shields.io/badge/license-MIT-green)

pocket-sync copies your Pocket AI recordings to your own server (audio, transcript, summaries, action items and the raw JSON) and adds **Pocket Library**: a web app for desktop and phone with the features of Pocket's Pro plan, running on your hardware. Several people can share one install, and each sees only their own recordings.

![Desktop — summary](docs/mockups/desktop-summary-light.png)

## Documentation

Full guides are in [`docs/`](docs/README.md):

- **Getting started:** [Installation](docs/install.md) · [Configuration](docs/configuration.md) · [Users and administration](docs/admin.md)
- **Using it:** [The library](docs/library.md) · [AI features](docs/ai.md) · [People and voices](docs/people-and-voices.md) · [Phone and uploads](docs/phone-and-uploads.md) · [Sharing and exports](docs/sharing-and-exports.md) · [Email and Daily Highlights](docs/email-and-highlights.md) · [Task and notes apps](docs/apps.md) · [Claude connector](docs/claude.md)
- **Reference:** [API](docs/api.md) · [Data and privacy](docs/data-and-privacy.md) · [Troubleshooting](docs/troubleshooting.md)

## What's new in 1.6.0

- **Multi-provider AI.** Use **OpenAI** (including audio transcription), **Anthropic Claude**, or any **OpenAI-compatible endpoint** (OpenRouter, Groq, LM Studio, vLLM) alongside Gemini and Ollama — per feature, with keys configurable in Settings → AI.
- **Interactive Action Items & Tasks view.** Tick tasks off, add your own, and manage open commitments across your whole library in the new **Tasks** tab.
- **People Directory & Meeting Prep.** Click anyone in the **People** tab to see their recordings, talk time, open tasks, and generate an AI **Meeting Prep** briefing.
- **Pins, local tags, private notes & transcript edits.** Pin recordings, add local tags, write searchable private notes, and correct individual transcript segments or speakers without touching Pocket's raw data.
- **SQLite FTS5 + Hybrid Semantic Search.** Instant incremental indexing with highlighted search snippets and optional vector embeddings.
- **Obsidian Vault sync, Outgoing Webhooks, Calendar matching (.ics) & In-browser Recorder.**
- **Expanded MCP connector (Claude & ChatGPT).** New people/notes tools, meeting prep prompts, and ChatGPT OAuth connector setup.

## What's new in 1.5.8

- **Rename a recording.** Tap its title (or the pencil next to it) to give it your own name. Syncing from Pocket never overwrites it, and **Use Pocket's name** puts the original back.

## What's new in 1.5.7

- **Connect Claude in one step.** Add Pocket Library as a custom connector in the Claude app or claude.ai, tap **Connect**, and approve. No token to copy. See [Use your recordings in Claude](#use-your-recordings-in-claude).

## What's new in 1.5.6

- **Pocket Library remembers people.** When you name a speaker, it learns who they are and what they sound like. New recordings are checked against the voices you know, so people are named even when nobody says their name, and the AI gets your People list as hints for everyone else. Voiceprints are made and kept on your server. See [People and voice recognition](#people-and-voice-recognition).

## What's new in 1.5.4

- **Swipe to archive or delete**, like Gmail. On a phone or tablet, swipe a recording right to archive it or left to delete it, with Undo. Choose what each direction does in Settings → Account.
- **Share links.** Share a recording's summary, action items, transcript and audio as a read-only web page that anyone with the link can open, no sign-in. Choose what it shows and how long it works, and turn it off any time. See [Sharing a recording](#sharing-a-recording).
- **Archive.** Archived recordings leave the library list but stay searchable and keep everything. Find them under **Archived** at the bottom of the list. There's also an Archive button on each recording and in Select mode. See [Archiving and swiping](#archiving-and-swiping).

## What's new in 1.5.3

- **Tidier Settings.** Settings is now split into pages (Account, Summaries, Email & highlights, Task & notes apps, Share from your phone, Claude connector, plus Users, AI, Server and Google for admins) instead of one long list. On a phone it opens to a menu.
- **Version and updates.** Settings → **About** shows the installed version and, for admins, whether a newer release is out, with its release notes. A dot on your avatar means an update is available. See [Updates](#updates).

## What's new in 1.5.0

- **Send recordings from your phone.** Share any audio file (Voice Memos, WhatsApp voice notes, other recorders) to Pocket Library from the iPhone or Android share sheet, or upload it on the web. It's transcribed with Gemini automatically and then works like any other recording. See [Send recordings from your phone](#send-recordings-from-your-phone) for step-by-step guides for iPhone and Android.

## What's new in 1.4.0

- **Delete recordings** from the library, one at a time or several at once, with **Undo**. Deleted recordings go to **Trash** for 30 days, where you can restore them or delete them for good. See [Deleting recordings](#deleting-recordings).
- Gemini overload (`503 UNAVAILABLE`) is now retried automatically, with fallback models and optional Ollama (from 1.3.1).

## What's new in 1.3.0

- **Claude connector:** search your recordings from any Claude chat. Pocket Library is now a read-only MCP server at `/mcp`; see [Use your recordings in Claude](#use-your-recordings-in-claude).

## What's new in 1.2.0

- **Ask Pocket** and **Deep Research** across your recordings, with citations that jump to the exact moment
- **Infographics** for any recording or research report
- **90 summary templates**, plus your own, and **automatic speaker names**
- **Send action items** to Todoist, Google Tasks, Linear, Asana, ClickUp, Notion or Google Keep
- **Emailed summaries** and **Daily Highlights**
- **Exports** to PDF, Word, Markdown, text, subtitles and audio, plus bulk ZIP
- AI runs on **Gemini or your own Ollama**, chosen per feature

Full details are in the [changelog](CHANGELOG.md).

## Pocket Pro features, self-hosted

| Pocket Pro feature | In Pocket Library |
|---|---|
| Highest-accuracy transcription | Pocket's transcript is always saved. Optionally, a second transcript from **Gemini**, per recording or automatically. |
| Live transcription while recording | **Not possible.** Recording and live transcription happen on Pocket's device and app. |
| Speakers named automatically | Recognises **people you've named before by their voice**, and the AI works out the rest from the conversation, using your People list as hints. Runs automatically on new recordings; you can also type names yourself. |
| Ask Pocket, unlimited, with Deep Research and infographics | **Ask** about one recording or your whole library, with citations that jump to the exact moment. **Deep Research** plans several searches and writes a cited report. **Infographics** for any recording or report. No limits. |
| Summaries kept forever | Everything is stored on your server, forever. |
| 80+ summary templates, plus your own | **90 built-in templates** in 12 categories (meetings, sales, lending, legal, product, learning, personal…), plus your own. One can run automatically on every new recording. |
| Summaries emailed to you | Through your own SMTP server, for each new recording. |
| Daily Highlights | A daily digest at the hour you choose, in the app and by email. |
| Exports: PDF, DOCX, Markdown, bulk export, no branding | PDF, Word, Markdown, text, SRT/VTT subtitles, raw JSON and audio. Bulk **ZIP** export of any selection. No branding. |
| Import audio from other apps | **Share sheet** on iPhone and Android, upload button and drag-and-drop on the web. Transcribed automatically with Gemini. |
| Use your recordings in Claude | **Claude connector** (MCP): Claude can search, read and cite your recordings from any chat. |
| Task and notes apps | **Todoist, Google Tasks, Linear, Asana, ClickUp, Notion** and **Google Keep** (Workspace accounts only). Send action items by hand, or automatically for every new recording. |

All AI features run on **Gemini** or your own **Ollama**, chosen per feature by an admin. And with the **Claude connector**, Claude itself can search your library.

## Screenshots

Taken from the real v1.3.0 app running against sample data (headless Chrome; desktop at 1440×900, phone at 390×844). The files are in [`docs/mockups/`](docs/mockups).

### Desktop

| Summary — light | Summary — dark |
| --- | --- |
| <img src="docs/mockups/desktop-summary-light.png" alt="Summary — light"> | <img src="docs/mockups/desktop-summary-dark.png" alt="Summary — dark"> |

| Summary templates | Transcript with speaker names |
| --- | --- |
| <img src="docs/mockups/desktop-templates-light.png" alt="Summary templates"> | <img src="docs/mockups/desktop-transcript-light.png" alt="Transcript with speaker names"> |

| Ask Pocket — library | Deep Research |
| --- | --- |
| <img src="docs/mockups/desktop-ask-light.png" alt="Ask Pocket — library"> | <img src="docs/mockups/desktop-research-light.png" alt="Deep Research"> |

| Ask about one recording | Infographic |
| --- | --- |
| <img src="docs/mockups/desktop-ask-recording-light.png" alt="Ask about one recording"> | <img src="docs/mockups/desktop-infographic-light.png" alt="Infographic"> |

| Daily Highlights | Search |
| --- | --- |
| <img src="docs/mockups/desktop-highlights-light.png" alt="Daily Highlights"> | <img src="docs/mockups/desktop-search-light.png" alt="Search"> |

| Export | Bulk export |
| --- | --- |
| <img src="docs/mockups/desktop-export-light.png" alt="Export"> | <img src="docs/mockups/desktop-bulk-export-light.png" alt="Bulk export"> |

| Settings | Task & notes apps |
| --- | --- |
| <img src="docs/mockups/desktop-settings-light.png" alt="Settings"> | <img src="docs/mockups/desktop-integrations-light.png" alt="Task & notes apps"> |

| AI, email & Google (admin) | Users (admin) |
| --- | --- |
| <img src="docs/mockups/desktop-ai-admin-light.png" alt="AI, email & Google (admin)"> | <img src="docs/mockups/desktop-users-light.png" alt="Users (admin)"> |

| Sign in |
| --- |
| <img src="docs/mockups/desktop-login-light.png" alt="Sign in"> |

| Claude connector | Trash |
|---|---|
| <img src="docs/mockups/desktop-claude-connector-light.png" alt="Claude connector settings"> | <img src="docs/mockups/desktop-trash-light.png" alt="Trash"> |

| Speakers recognised by voice | People & voices |
|---|---|
| <img src="docs/mockups/desktop-voices-speakers-light.png" alt="Speakers recognised by voice"> | <img src="docs/mockups/desktop-people-light.png" alt="People and voices settings"> |

| Share a recording | The shared page |
|---|---|
| <img src="docs/mockups/desktop-share-dialog-light.png" alt="Share dialog"> | <img src="docs/mockups/desktop-shared-page-light.png" alt="A shared recording"> |

| Settings | About and updates |
|---|---|
| <img src="docs/mockups/desktop-settings-light.png" alt="Settings"> | <img src="docs/mockups/desktop-about-light.png" alt="About: version and update available"> |

| Uploaded recording, transcribing | Share from your phone (settings) |
|---|---|
| <img src="docs/mockups/desktop-upload-light.png" alt="Uploaded recording being transcribed"> | <img src="docs/mockups/desktop-share-settings-light.png" alt="Share from your phone settings"> |

### Phone

| Library — light | Library — dark | Connect your Pocket |
| --- | --- | --- |
| <img src="docs/mockups/phone-library-light.png" alt="Library — light" width="240"> | <img src="docs/mockups/phone-library-dark.png" alt="Library — dark" width="240"> | <img src="docs/mockups/phone-connect-light.png" alt="Connect your Pocket" width="240"> |

| Summary — light | Summary — dark | Transcript — light | Transcript — dark |
| --- | --- | --- | --- |
| <img src="docs/mockups/phone-summary-light.png" alt="Summary — light" width="180"> | <img src="docs/mockups/phone-summary-dark.png" alt="Summary — dark" width="180"> | <img src="docs/mockups/phone-transcript-light.png" alt="Transcript — light" width="180"> | <img src="docs/mockups/phone-transcript-dark.png" alt="Transcript — dark" width="180"> |

| Ask Pocket | Infographic | Daily Highlights |
| --- | --- | --- |
| <img src="docs/mockups/phone-ask-light.png" alt="Ask Pocket" width="240"> | <img src="docs/mockups/phone-infographic-light.png" alt="Infographic" width="240"> | <img src="docs/mockups/phone-highlights-light.png" alt="Daily Highlights" width="240"> |

| Settings — light | Settings — dark | Claude connector | Trash |
| --- | --- | --- | --- |
| <img src="docs/mockups/phone-settings-light.png" alt="Settings — light" width="180"> | <img src="docs/mockups/phone-settings-dark.png" alt="Settings — dark" width="180"> | <img src="docs/mockups/phone-claude-connector-light.png" alt="Claude connector" width="180"> | <img src="docs/mockups/phone-trash-light.png" alt="Trash" width="180"> |

| Swipe to archive | Archived | Shared page (dark) |
| --- | --- | --- |
| <img src="docs/mockups/phone-swipe-light.png" alt="Swiping a recording to archive it" width="240"> | <img src="docs/mockups/phone-archived-light.png" alt="Archived recordings" width="240"> | <img src="docs/mockups/phone-shared-page-dark.png" alt="A shared recording on a phone" width="240"> |

| Uploaded recording | Share from your phone | About and updates |
| --- | --- | --- |
| <img src="docs/mockups/phone-upload-light.png" alt="Uploaded recording" width="240"> | <img src="docs/mockups/phone-share-settings-light.png" alt="Share from your phone" width="240"> | <img src="docs/mockups/phone-about-light.png" alt="About and updates" width="240"> |

## Users

- **Accounts:** username and password, stored as scrypt hashes, with signed sessions. Changing or resetting a password signs that user out everywhere else.
- **Separate libraries:** each user connects their own Pocket API key (checked with Pocket before saving) and sees only their own recordings, chats, highlights and app connections.
- **One webhook URL for everyone:** each person's webhook secret identifies whose recording a delivery belongs to.
- **Admins** add users, reset passwords, make or remove admins, and remove users. A removed user's files are kept in `data/removed-users/`.

## Using Pocket Library

- **Library:** recordings grouped by day, full-text search across titles, transcripts, summaries and speakers, and tag and speaker filters. **Select** lets you pick recordings for a bulk ZIP export or to delete them.
- **Summary tab:** Pocket's summary plus any you've written with a template, as tabs. **New summary** offers 90 templates. Below the summary is an action-item list: **Find with AI** adds items Pocket missed, and each item, or all of them, can be sent to a connected app. A label shows where each item has already been sent.
- **Transcript tab:** click any line to play from there; the current line follows playback. **Rename** a recording by tapping its title (or the pencil next to it): Enter or clicking away saves, Esc cancels. Your name is kept separately from Pocket's, so syncs never overwrite it; the original name still works in search, and **Use Pocket's name** brings it back.

The speaker chips at the top let you type names (suggesting people you know) or use **Identify speakers**. Each chip shows how it was named: **VOICE 92%** (recognised by voice) or **AI** (worked out from the conversation). Names you type are never overwritten.
- **Ask tab:** a chat about one recording. Citations like `1 · 11:26` jump to that moment.
- **Infographic tab:** a one-page visual summary (key numbers, highlights, timeline, a quote, people, next steps) that you can print or save as PDF.
- **Ask** (top nav): chat across your whole library. **Deep Research** plans 4–6 searches, reads the matching passages, and writes a report with findings, a timeline, open questions and citations. Any answer can become an infographic.
- **Highlights** (top nav): your Daily Highlights by day. **Write highlights** makes today's or yesterday's on demand.
- **Export:** PDF, Word, Markdown, text, SRT/VTT subtitles, raw JSON or the original audio, with or without the transcript.
- **Send:** one task per action item (Todoist, Google Tasks, Linear, Asana, ClickUp), or one page per recording with the summary and a checklist (Notion, Google Keep).

### People and voice recognition

Name a speaker once and Pocket Library remembers them:

1. **You name someone.** Type a name on a speaker chip (it suggests people you already know). Pocket Library adds them to **Settings → People & voices** and, if the recording has audio, saves a **voiceprint**: a short numeric fingerprint of how they sound.
2. **A new recording arrives.** Each speaker is compared with the voices you know. A match is named straight away and marked **VOICE 92%** (how similar it sounded). Nobody has to say the name.
3. **The AI fills in the rest** from the conversation (introductions, people addressing each other), using your People list and the notes you add ("coworker", "client at Acme") as hints, marked **AI**.
4. **You stay in charge.** Names you type are never changed. If a match is wrong, type the right name: that fixes this recording and teaches the voice for next time.

**Settings → People & voices** lists everyone, with how many recordings their voice was learned from and when they were last heard. You can add a note, rename (renaming onto an existing name merges the two), **Forget voice**, or **Remove** someone. **Learn voices from speakers I've already named** goes through your existing recordings once. Each person can turn voice recognition off for themselves.

Good to know:

- **Privacy:** voiceprints are made by a small speaker-recognition model (CAM++, about 30 MB) that runs on your server's CPU. Nothing is sent anywhere. Deleting a person deletes their voiceprints, and deleting a recording for good deletes voiceprints learned from it.
- **Speed:** a few seconds per recording; no GPU needed.
- **Accuracy:** it works best with at least a few seconds of clear speech from someone, and gets better as it hears them in more recordings (it keeps up to 12 samples per person). Speakerphones, crosstalk and very short turns are harder. A match needs 65% similarity and must clearly beat the next-closest person; change this with `VOICE_THRESHOLD` (for example `0.7` for fewer, surer matches).
- Admins can turn it off for everyone with `VOICE_ID=false`.

### Sharing a recording

**Share** on a recording makes a link to a read-only page that anyone with the link can open, without signing in, for example to send a meeting summary to someone who was there.

1. Open the recording and tap **Share**.
2. Choose what the page shows: **Summary** (pick which one if you have several), **Action items**, **Transcript** and **Audio**. Clicking a time in the transcript plays the audio from there.
3. Choose how long the link works: **1 day**, **7 days**, **30 days** or **No expiry**, then **Create link**. It's copied for you, and on a phone **Share…** opens the share sheet.

- The page shows the recording as it is now, so renaming a speaker or writing a new summary updates it.
- **Turn off** a link in the Share dialog, or see all your links, with view counts, in **Settings → Shared links**.
- Links stop working while the recording is in Trash, start again if you restore it, and are removed when it's deleted for good.
- The page only shows that one recording. It can't be used to reach anything else, and it asks search engines not to index it.
- Links use the public address from **Settings → Server** if set. Behind Pangolin or another sign-in proxy, let `/s/` through without sign-in (see below).

### Archiving and swiping

**Archive** moves a recording out of your library list without deleting anything, like archiving an email in Gmail:

- Archived recordings still turn up when you **search** (marked **ARCHIVED**), and Ask, Daily Highlights, exports and the Claude connector still use them.
- Open them from **Archived** at the bottom of the library list. **‹ Library** goes back.
- Move one back with the same button on the recording (**Move to library**), with **Select → Move to library**, or by swiping it in the Archived view.

**Swipe** (phone or tablet, in the browser or the installed app):

| Swipe | Default | What you see |
|---|---|---|
| Right → | **Archive** (in Archived: Move to library) | Green |
| ← Left | **Delete** (to Trash) | Orange |

- Swipe past about a third of the width, or flick, to do it. A shorter swipe springs back.
- Every swipe shows a message with **Undo**.
- Change what each direction does, or turn a direction off, in **Settings → Account → Swipe actions**.
- On a computer, use the **Archive** button on a recording, or **Select** to archive several at once.

### Deleting recordings

- **Delete** a recording with the trash icon on its page, or pick several in **Select** mode and press **Delete**. A message with **Undo** appears for a few seconds.
- Deleted recordings go to **Trash** (link at the bottom of the library). From there you can **Restore** one, **Delete forever**, or **Empty Trash**. Anything in Trash longer than 30 days is deleted for good automatically (change this with `TRASH_DAYS` in `.env`).
- **Only this server is affected.** Pocket's API has no way to delete recordings, so the recording stays in your Pocket account. Pocket Library remembers what you deleted and won't download it again, even on a full sync.
- Changed your mind after deleting for good? It's listed under **Deleted for good** in Trash; **Sync again from Pocket** downloads it again.
- Restoring brings back everything: summaries, speaker names, action items and infographics. Deleting for good also removes that recording's chats.

## Send recordings from your phone

Any audio file can be added to your library, not just Pocket recordings: voice memos, WhatsApp voice notes, calls from another recorder app. Uploads are transcribed with **Gemini** automatically, with speakers told apart, and then get everything a Pocket recording gets: summaries, Ask, speaker names, action items, exports, your automations and the Claude connector. They're tagged **Uploaded** and stay on your server; they aren't added to your Pocket account.

| | How it appears in the share sheet | Signs in with |
|---|---|---|
| **iPhone / iPad** | **Send to Pocket Library** (a Shortcut) | An upload token |
| **Android** | **Pocket Library** (the installed web app) | Your normal sign-in |
| **Android, other browsers** | Your own name (the HTTP Shortcuts app) | An upload token |
| **Computer** | The upload button next to sync, or drag and drop | Your normal sign-in |

### Before you start

- **https:** your phone must reach Pocket Library over https, through your reverse proxy (for example `https://pocket.example.com`). Phones refuse to install web apps or send files to plain http addresses.
- **Gemini:** an admin must set `GEMINI_API_KEY`. Ollama can't transcribe audio.
- **Upload token (iPhone and HTTP Shortcuts only):** in Pocket Library, open **Settings → Share from your phone** and tap **Create upload token**. Copy it right away; it starts with `psk_` and is only shown once. Upload tokens can add recordings but can't read anything. Revoke one there if a phone is lost.

### iPhone and iPad: the Shortcut

iOS doesn't let web apps appear in the share sheet, so a Shortcut does the upload.

#### Option A: one tap (recommended)

1. On your iPhone, open Pocket Library (for example `https://pocket.example.com/#settings/phone`), go to **Settings → Share from your phone** and tap **Set up on this iPhone**. It makes your personal Shortcut URL, copies it, and opens the Shortcut.
2. On the **Add Shortcut** screen, tap the box, choose **Paste**, and tap **Add Shortcut**.

That's it. The [Shortcut](https://www.icloud.com/shortcuts/a5d4d41806b94f86ab544872dd48f1e6) is the same for everyone and contains no address or token; your own URL is what you paste. Prefer to add it by hand? Open that link on your iPhone, paste your Shortcut URL from Settings → Share from your phone (**Create upload token**), and tap **Add Shortcut**.

#### Option B: build it yourself (about 2 minutes)

1. In Pocket Library, open **Settings → Share from your phone**, tap **Create upload token**, and copy the **Shortcut URL**. It's shown once and includes your token.
2. Open the **Shortcuts** app, tap **+**, and name the shortcut **Send to Pocket Library**.
3. Tap **ⓘ** and turn on **Show in Share Sheet**. Back in the editor, tap the **Receive … input from Share Sheet** line at the top and choose only **Media** and **Files**.
4. Add these actions (search for each name):

   | # | Action | Set it to |
   |---|---|---|
   | 1 | **Get Contents of URL** | Paste your Shortcut URL. Tap **Show More**: **Method** `POST`, **Request Body** `Form`, then **Add new field → File** with key `file` and value **Shortcut Input**. |
   | 2 | **Show Result** (optional) | *Contents of URL*. Shows “Uploaded …” after each share. |

5. Tap **Done**.

Prefer to keep the token out of the URL? Use the plain upload URL (`https://pocket.example.com/api/upload`) and add a header `Authorization` with the value `Bearer psk_…` instead. Tokens in URLs are hidden from Pocket Library's own logs either way.

#### Using it

In **Voice Memos**, select a recording, tap **⋯ → Share** (or the share icon) and choose **Send to Pocket Library**. The same works from **Files**, **WhatsApp** (press and hold a voice note → **Forward → Share**) and most recorder apps. The first time, iOS asks to allow the Shortcut to connect to your server: choose **Always Allow**.

The recording appears in your library straight away with a **Transcribing…** banner.

#### Publishing your own Shortcut link (for the person who runs the server)

Pocket Library has the shared Shortcut built in. To use your own instead, make it like this and set its link as `IOS_SHORTCUT_URL`:

1. In **Shortcuts**, tap **+** and name it **Send to Pocket Library**. Tap **ⓘ**, turn on **Show in Share Sheet**, then tap the **Receive … input** line and choose only **Files** and **Media**.
2. Add **Text** and type `paste-your-url-here`.
3. Add **Get Contents of URL**. Tap the URL box and choose the **Text** variable. **Show More**: Method `POST`, Request Body `Form`, **Add new field → File**, key `file`, value **Shortcut Input**.
4. Add **Get Dictionary Value**: Value for `message` in *Contents of URL*. Then add **Show Notification** with *Dictionary Value*.
5. Tap **ⓘ** → **Setup** (called Import Questions on some versions) → **Add Question**, choose the **Text** action, and ask “Paste your Shortcut URL from Pocket Library”. Tap **Done**.
6. Tap the share icon → **Copy iCloud Link**, and set it as `IOS_SHORTCUT_URL` in `.env`.

#### Behind Pangolin, Authelia or Cloudflare Access?

If your proxy asks you to sign in before you reach Pocket Library, the Shortcut can't get past that sign-in, and iOS shows **“connection lost”**. Let these paths through without the proxy's sign-in; Pocket Library checks its own tokens on them:

| Path | Used by |
|---|---|
| `/api/upload` | iPhone Shortcut, HTTP Shortcuts |
| `/s/` | Share links |
| `/mcp`, `/oauth/*`, `/.well-known/*` | Claude connector |
| `/webhook` | Pocket's webhook |

In **Pangolin**: open the resource → **Rules**, turn rules on, and add a rule with action **Bypass Auth**, match **Path**, value `/api/upload` (and the same for `/s/` and the others you use).

### Android: install the app

1. On your phone, open your Pocket Library address in **Chrome** and sign in.
2. Tap **⋮ → Add to Home screen → Install** (on some phones it says **Install app**).
3. In your recorder, **Files**, **Google Recorder** or **WhatsApp** (press and hold a voice note → **Share**), tap **Share** and choose **Pocket Library**.

It opens on the new recording while it's transcribed. It uses your normal sign-in, so no token is needed. If you're signed out, it asks you to sign in and share again.

Not seeing **Pocket Library** in the share sheet? Check that you opened it over **https**, that you installed it (not just added a bookmark), and that you've opened the installed app once. Uninstalling and installing again refreshes it after an upgrade.

### Android: HTTP Shortcuts (Firefox, Samsung Internet, or no install)

If you'd rather not install the web app, the free, open-source **HTTP Shortcuts** app (Google Play or F-Droid) can do the same job with an upload token:

1. Create a new **Regular Shortcut** named **Pocket Library**.
2. **Basic Request Settings:** method **POST**, URL `https://pocket.example.com/api/upload`.
3. **Request Headers:** add `Authorization` with the value `Bearer psk_…` (your upload token).
4. **Request Body / Parameters:** choose **Form Data (multipart)** and add a **File** parameter with the key `file`.
5. **Trigger & Execution Settings:** turn on receiving files shared from other apps.
6. **Response Handling:** show the response as a message (optional).

Then choose **Pocket Library** from the share sheet as above.

### On a computer

Use the upload button (↑) next to the sync button, or drag audio files onto the page.

### How transcription works

- Only recordings **without a transcript** are transcribed. Pocket recordings already have Pocket's transcript and are never sent; the separate "Gemini transcript" option for them is unchanged.
- If Gemini is busy, it retries and uses your fallback models. If it still fails, the recording shows **Not transcribed yet** with **Try again**.
- Uploads waiting to be transcribed when the server restarts are picked up again.
- Sharing the same file twice keeps the first copy.
- Generic file names like "New Recording 14" or "AUD-20261214-WA0003" get a title written by AI from the transcript; meaningful names are kept.
- Supported: m4a, mp3, wav, ogg, opus, flac, aac, webm, aiff. Maximum size is 500 MB (`UPLOAD_MAX_MB`).

### Troubleshooting

| What you see | What to do |
|---|---|
| Shortcut: “This token can't upload” | You pasted a Claude connector token. Create an **upload** token in Settings → Share from your phone. |
| Shortcut: “Connection lost” | A proxy sign-in (Pangolin, Authelia, Cloudflare Access) is blocking it. See [Behind Pangolin, Authelia or Cloudflare Access?](#behind-pangolin-authelia-or-cloudflare-access). Also check the proxy's upload size limit. |
| Shortcut: “Could not connect to the server” | Check the address works in Safari on the phone and starts with `https://`. |
| “Unsupported file type” | The app shared something that isn't audio, or an unusual format. Export or convert it to m4a or mp3. |
| “File is larger than 500 MB” | Raise `UPLOAD_MAX_MB`, and check your reverse proxy's upload limit too (nginx `client_max_body_size`). |
| Stuck on **Not transcribed yet** | Check `GEMINI_API_KEY` is set and tap **Try again**. The error message says what went wrong. |

## Updates

Settings → **About** shows which version you're running. For admins, Pocket Library also checks GitHub for a newer release (once every six hours) and, when there is one:

- shows a dot on your avatar and on **About**, and "x.y.z available" at the bottom of the Settings menu;
- shows the release notes, with a link to the release on GitHub and a **Check now** button.

To update, change the image tag in your compose file (for example `ghcr.io/mstras/pocket-sync:1.5.8`, or use `:latest`), then pull and redeploy. Your recordings and settings live in the data folder and are kept.

The check is one anonymous request to `api.github.com`; nothing about your server or recordings is sent. Turn it off with `UPDATE_CHECK=false` in `.env`. Regular users see the version, but not update notices, since only an admin can update.

## Setting up AI, email and apps

### AI (admin: Settings → AI)

- **Gemini:** set `GEMINI_API_KEY` in `.env`, and optionally `GEMINI_MODEL`. Gemini handles long recordings in one pass.
- **Ollama:** enter its URL (for example `http://ollama:11434`) and a model (for example `llama3.1:8b`). It's free and private. Long recordings are condensed chunk by chunk first, so it's slower and less precise.
- **When Gemini is overloaded** (503 "high demand") or rate-limited (429), Pocket Library retries with increasing waits, then tries your **fallback models** (default `gemini-3.5-flash-lite`), then **Ollama** if one is set up. The progress line shows what's happening. Change these under Settings → AI or with `GEMINI_FALLBACK_MODELS`, `GEMINI_RETRIES` and `FALLBACK_TO_OLLAMA`.
- **Per feature:** choose Gemini or Ollama separately for summaries, speaker names, Ask, Deep Research, infographics, Daily Highlights and action-item extraction. **Test** buttons check each provider.

### Automations (each user: Settings → Summaries)

These are speaker naming, a summary template for every new recording, and a Gemini transcript for every new recording. To avoid a flood of AI calls and emails when someone connects an account with years of history, automations only run on recordings made **after** they were switched on.

### Email (admin: Settings → Server; each user: Settings → Email & highlights)

The admin adds an SMTP server: for Gmail that's `smtp.gmail.com`, port 587, STARTTLS and an [app password](https://myaccount.google.com/apppasswords). The admin also sets the **public URL** of the app, which is used for "Open in Pocket Library" links in emails and tasks. Each user then sets their own address, turns on summary emails and/or Daily Highlights, and picks the hour and time zone.

### Task & notes apps (each user: Settings → Task & notes apps)

| App | What you need | What gets sent |
|---|---|---|
| Todoist | API token (Settings → Integrations → Developer); optionally a project | One task per action item |
| Linear | Personal API key; a team | One issue per action item |
| Asana | Personal access token; a workspace, optionally a project | One task per action item, assigned to you |
| ClickUp | API token and the list's URL | One task per action item |
| Google Tasks | Click **Connect with Google** (the admin adds a Google OAuth client once, under Settings → Google) | One task per action item |
| Notion | An integration secret, plus the database's URL (share the database with the integration first) | One page per recording: summary plus a to-do list |
| Google Keep | **Google Workspace only.** The admin adds a service account with domain-wide delegation for `https://www.googleapis.com/auth/keep`, and each user enters their Workspace email | One note per recording: a checklist, or the summary |

Turn on **Send automatically** on any app to send new recordings' action items (or a page) as they arrive. Nothing is sent twice.

## Use your recordings in Claude

Pocket Library includes a **read-only MCP server** at `/mcp`, so Claude can search and read your recordings in any chat: “what did we decide about the budget last week?”, “list everything I committed to in November”, “summarise my calls with Acme”.

**In the Claude app (iPhone, Android, desktop) or claude.ai:**

1. In Claude, open **Settings → Connectors → Add custom connector**. Name it *Pocket Library* and paste the connector URL from **Settings → Claude connector** in Pocket Library (for example `https://pocket.example.com/mcp`). Tap **Add**.
2. Tap **Connect**. A Pocket Library page opens: sign in if asked, then tap **Allow**.
3. Turn the connector on in a chat.

Claude signs in with OAuth: it registers itself, you approve read-only access once, and it renews its own sign-in. Connected apps are listed in **Settings → Claude connector**, where **Disconnect** cuts them off immediately.

**Claude Code, Claude Desktop's config file, or other MCP apps** that take a fixed token: in **Settings → Claude connector → Claude Code, Claude Desktop config, or other MCP apps**, create a token and send it as the header `Authorization: Bearer psk_…`.

**Behind Pangolin, Authelia or Cloudflare Access?** Claude's servers must reach `/mcp`, `/oauth/*` and `/.well-known/*` without your proxy's sign-in; Pocket Library checks its own tokens there. If Claude says *"Couldn't register with the sign-in service"*, this is almost always why.

**Tools Claude gets:** `search_recordings` (full-text search with date, tag and speaker filters), `list_recordings`, `get_recording` (summaries, action items and transcript), `get_transcript` (paged), `get_action_items` (across recordings), `get_daily_highlights` and `library_overview`. Every tool is read-only: Claude can't change, send or delete anything.

**Requirements and safety**
- Claude connects from Anthropic's cloud, so `/mcp` must be reachable from the internet over **HTTPS on the standard port** through your reverse proxy. Set the public URL under Settings → Server so the right address is shown.
- Each connection only sees its owner's library. Disconnect or revoke in Settings and it stops working immediately. Tokens are stored as SHA-256 hashes; tokens from Claude's sign-in last 24 hours and are renewed by Claude.
- Results include links back into Pocket Library, so Claude can point you to the exact recording.
- Other MCP clients (Claude Code, Claude Desktop, any MCP-compatible tool) can use the same URL and header.

## Layout on disk

```
data/
  users/<username>/recordings/2026/2026-11-27_Team-sync_ab12cd34/
    audio.m4a             # original audio
    transcript.md         # Pocket's transcript
    transcript.gemini.md  # Gemini transcript (optional)
    summary.md            # Pocket's summary
    summaries/            # template summaries: <template>.md + index.json
    speakers.json         # names you or the AI gave each speaker
    actions.json          # action items found by AI
    infographic.json
    recording.json        # full API response
  users/<username>/deleted/   # recordings deleted in Pocket (moved, never removed)
  users/<username>/trash/     # recordings you deleted here; removed after TRASH_DAYS
  removed-users/              # files of users an admin removed
  exports/<username>/         # bulk-export ZIPs, deleted after a day
  state.db                    # users, settings, chats, highlights, app connections
```

## Setup

1. Make a folder for the stack and its data, e.g. `mkdir -p ~/pocket-sync/data && cd ~/pocket-sync`
2. Put [`docker-compose.yml`](docker-compose.yml) and a `.env` (copied from [`.env.example`](.env.example)) in that folder. Set `ADMIN_USERNAME` and `UI_PASSWORD` for the first admin. Add `POCKET_API_KEY` too if you like, or paste it in Settings later.
3. Run `docker compose up -d` (or deploy it as a stack in Portainer, Dockge or similar). The compose file pulls the prebuilt image `ghcr.io/mstras/pocket-sync:1.5.8`. To build from source instead, switch `image:` for `build: .` in the compose file.
4. Point your reverse proxy at port 8095, e.g. `https://pocket.example.com`.
5. Sign in and add the other users under **Settings → Users**. Each of them signs in, pastes their Pocket API key, and optionally sets up the webhook for instant sync (see below).

### Connect your Pocket account

Each user does this for their own account, under **Settings → Account** in Pocket Library.

1. In the Pocket app, create an API key (format `pk_…`) and paste it into **Pocket API key**. pocket-sync checks the key with Pocket before saving it, then starts copying your history.

### Instant sync with a webhook (optional)

Without a webhook, pocket-sync checks Pocket every 30 minutes (`POLL_INTERVAL_MINUTES`). With one, new recordings show up within seconds.

1. In the Pocket app's **integrations** screen, create a webhook. For the URL, use your pocket-sync address plus `/webhook`, e.g. `https://pocket.example.com/webhook`. **Settings → Account** shows the exact URL, with a Copy button.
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

## API

Everything the app does goes through a JSON API that you can call yourself with a session cookie.

| Area | Endpoints |
|---|---|
| Recordings | `GET /api/recordings` (`q`, `tag`, `speaker`, `date_from`, `date_to`), `GET /api/recordings/{id}`, `GET …/audio`, `POST …/sync`, `POST …/gemini`, `DELETE /api/recordings/{id}`, `POST /api/recordings/delete` (`ids`) |
| Uploads | `POST /api/upload` (multipart `file`, optional `title`, `recorded_at`; session with `X-Pocket-Upload: 1`, or `Authorization: Bearer psk_…` upload token), `POST /share-target` (Android), `POST …/transcribe` |
| Share links | `GET`/`POST /api/recordings/{id}/shares` (`parts`, `expires` 1/7/30/never, `summary_key`), `GET /api/shares`, `DELETE /api/shares/{id}`; public page `/s/{token}` |
| Rename | `PUT /api/recordings/{id}/title` (`title`; empty for the original name) |
| Archive | `POST /api/recordings/{id}/archive`, `DELETE /api/recordings/{id}/archive`, `POST /api/recordings/archive` (`ids`, `archived`), `GET /api/recordings?archived=1` |
| Trash | `GET /api/trash`, `POST /api/trash/{id}/restore`, `DELETE /api/trash/{id}`, `DELETE /api/trash` (empty), `POST /api/trash/{id}/resync` |
| Summaries | `GET /api/templates`, `POST/PUT/DELETE /api/templates[/{id}]`, `GET/POST …/summaries`, `DELETE …/summaries/{template}` |
| Speakers & actions | `GET/PUT …/speakers`, `POST …/speakers/auto`, `GET …/actions`, `POST …/actions/extract` |
| Ask | `GET/POST /api/chats`, `GET/DELETE /api/chats/{id}`, `POST /api/chats/{id}/messages` (`mode`: `ask` or `research`), `POST …/messages/{mid}/infographic` |
| Infographics & highlights | `GET/POST …/infographic`, `GET/POST /api/highlights` |
| Export | `GET …/export/{pdf,docx,md,txt,srt,vtt,json,audio}`, `POST /api/export` (bulk ZIP), `GET /api/exports/{file}` |
| Apps | `GET /api/integrations`, `PUT/DELETE /api/integrations/{app}`, `POST …/send`, Google OAuth at `/api/integrations/google/start` |
| Settings | `GET/PUT /api/settings`, `POST /api/email/test`; admin: `/api/admin/ai`, `/api/admin/email`, `/api/admin/google`, `/api/users` |
| Jobs | Long tasks return `{"job": id}`; poll `GET /api/jobs/{id}` |
| Claude connector | `POST /mcp` (MCP Streamable HTTP, `Authorization: Bearer psk_…`), `GET/POST /api/tokens`, `DELETE /api/tokens/{id}` |
| Sync | `POST /webhook` (HMAC; the signature identifies the user), `POST /sync[?full=true]` (admin session or `Bearer $ADMIN_TOKEN`), `GET /healthz` |

Requests that change things only accept JSON bodies, and failed sign-ins are rate-limited (10 per IP per 10 minutes).

## Notes

- Pocket API keys, app tokens and the SMTP password are stored in `state.db`. Keep the `data` folder private and back it up like any other secret store.
- AI output is only as good as the model and the transcript. Summaries are told to use only what's in the recording and to say "Not discussed" rather than guess, but check anything important.
- Some details aren't in Pocket's docs: the audio format, the timestamp units, and the shape of the summary data. The code handles the likely variants and always writes the raw `recording.json`. If something looks wrong, open an issue and attach that file.

## License

[MIT](LICENSE) © 2026 mstras. pocket-sync is an independent project and isn't affiliated with Pocket. It uses Pocket's public API under your own account and API key.
