# Sharing and exports

## Share links

**Share** on a recording makes a link to a read-only page that anyone with the link can open without signing in, for example to send meeting notes to someone who was there.

1. Open the recording and tap **Share**.
2. Choose what the page shows:
   - **Summary** (pick which one if you have several)
   - **Action items** (when both are ticked, the summary's own action-item section is dropped so they aren't listed twice)
   - **Transcript**, with speaker names and times
   - **Audio**, with a player; tapping a time in the transcript plays from there
3. Choose how long it works: **1 day**, **7 days**, **30 days** or **No expiry**.
4. Tap **Create link**. It's copied for you. On a phone, **Share…** opens the share sheet.

Good to know:

- **The page is live.** It shows the recording as it is now, so renaming it or a speaker, or writing a new summary, updates the page.
- **One recording only.** The link can't be used to reach anything else in your library, and the page asks search engines not to index it.
- **Turn off** a link in the recording's Share dialog, or in **Settings → Shared links**, which lists all your links with view counts and when each was last opened.
- Links stop working while the recording is in Trash, start again if it's restored, and are deleted when it's deleted for good.
- Links use the public address from **Settings → Server** when set.
- **Behind a proxy sign-in** (Pangolin, Authelia, Cloudflare Access)? Let `/s/` through, or people will hit your proxy's sign-in page. See [Installation](install.md#if-your-proxy-has-its-own-sign-in-pangolin-authelia-authentik-cloudflare-access).

## Exports

**Export** on a recording downloads it as:

| Format | Contains |
|---|---|
| **PDF** | Title, details, summary, action items and transcript, ready to print |
| **Word (.docx)** | The same, editable |
| **Markdown (.md)** | The same, as plain Markdown (good for Obsidian and notes apps) |
| **Plain text (.txt)** | Plain text |
| **Subtitles (.srt, .vtt)** | The transcript with timings, for video players and editors |
| **Raw data (.json)** | Everything as structured data |
| **Audio** | The original audio file (same as ⤓) |

The export uses your newest template summary, or Pocket's if you haven't written one. Untick **Include transcript** to leave it out. No branding is added. Through the API you can pick the summary with `?summary=<template>` (`pocket` for Pocket's, `none` for no summary).

### Bulk export

1. In the library, tap **Select** and tick the recordings you want.
2. Tap **Export**, tick one or more formats (Markdown, PDF, Word, Text, Subtitles) and **Include audio** if you want it, then **Download ZIP**.
3. Pocket Library builds a ZIP in the background, with a folder for each recording, and downloads it when it's ready.

ZIPs are kept for a day in `data/exports/<username>/`, then deleted.

To export through the API (for example, everything for a backup), see [API → Export](api.md#export).

## Other ways to get recordings out

- **Email:** summaries of each new recording, and Daily Highlights. See [Email and Daily Highlights](email-and-highlights.md).
- **Task and notes apps:** action items to Todoist, Google Tasks, Linear, Asana or ClickUp, or a page to Notion or Google Keep. See [Task and notes apps](apps.md).
- **Claude:** ask about your recordings in any Claude chat. See [Claude connector](claude.md).
- **The files themselves:** every recording is a folder of plain files on your server. See [Data and privacy](data-and-privacy.md#what-is-stored-where).
