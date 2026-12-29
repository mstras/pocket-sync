# The library

Pocket Library works in any modern browser on desktop, tablet and phone. On a phone you can also install it as an app (see [Phone and uploads](phone-and-uploads.md#install-the-app-recommended)); it then opens full screen, like a native app.

## The library list

Recordings are listed newest first, grouped by day. Each shows its title, a one-line preview, its length and tags, plus badges when something applies:

| Badge | Meaning |
|---|---|
| **GEMINI** | Has a Gemini transcript as well as Pocket's |
| **NO AUDIO** | Only the text was downloaded |
| **TRANSCRIBING** / **NOT TRANSCRIBED** | An uploaded recording being, or failed to be, transcribed |
| **ARCHIVED** | Shown in search results for an archived recording |
| **Uploaded** tag | Came from your phone or an upload, not from Pocket |

At the top of the list:

- **↑ Upload** adds an audio file from your computer. You can also drag audio files onto the page. See [Phone and uploads](phone-and-uploads.md).
- **↻ Sync** checks Pocket for new recordings now.
- **Library / Ask / Highlights** switch between your recordings, [Ask](ai.md#ask) and [Daily Highlights](email-and-highlights.md#daily-highlights).

At the bottom of the list are **Archived · N** and **Trash · N** when you have any.

## Search and filters

- **Search** looks through titles (yours and Pocket's), transcripts, summaries, speaker names and tags. Every word must match, in any order.
- **Tag chips** under the search box filter by Pocket's tags.
- **Speaker** filter: show recordings where someone spoke.
- Search also finds **archived** recordings (marked ARCHIVED), like Gmail.

## The recording page

The header shows the date, time, length and number of speakers, then the title and the actions:

| Button | What it does |
|---|---|
| ✎ (next to the title) | [Rename](#renaming-a-recording) |
| **Gemini transcript** | Makes a second transcript with Gemini (Pocket recordings with audio) |
| **Re-sync** | Downloads the recording again from Pocket |
| ⤓ | Downloads the original audio |
| **Export** | PDF, Word, Markdown, text, subtitles, JSON or audio. See [Sharing and exports](sharing-and-exports.md#exports). |
| **Share** | Makes a share link. See [Sharing and exports](sharing-and-exports.md). |
| 🗄 | Archive (or **Move to library** when archived) |
| 🗑 | Delete (to Trash) |
| **Send** | Sends action items or a page to a connected app. See [Task and notes apps](apps.md). |

### The player

The player sits at the bottom. Tap ▶ to play, **−15 / +15** to skip, and **1×** to change speed (up to 2×). The waveform shows where you are; tap it to jump. Anything that shows a time, such as transcript lines and citations, jumps the player there.

### Tabs

- **Summary:** Pocket's summary, plus any summaries you've written with templates, each as a tab. **New summary** writes another one from any of the [90 templates](ai.md#summaries-and-templates). Below it is the **action item** list, with **Find with AI**, **Send all**, and a checkbox for each item.
- **Transcript:** the full transcript with speaker names and timestamps. Tap any line to play from there; the current line follows playback. Speaker chips at the top let you name speakers. See [People and voices](people-and-voices.md). If there's a Gemini transcript, you can switch between the two.
- **Ask:** a chat about just this recording. See [Ask](ai.md#ask).
- **Infographic:** a one-page visual summary to print or save as PDF. See [Infographics](ai.md#infographics).

## Renaming a recording

Tap the title, or the pencil (✎) next to it, and type a new name. **Save**, **Enter** or tapping away saves it; **Cancel** or **Esc** leaves it as it was.

- Your name is stored separately from Pocket's, so a sync or **Re-sync** never overwrites it.
- It's used everywhere: the list, search, Trash, share links, emails, exports and the Claude connector. Searching for the original name still finds it.
- To undo, tap the title and choose **Use Pocket's name** (or **Use the original name** for uploads).
- **✨ Suggest** writes a title from what was said, Pocket-style. It fills the box; nothing is saved until you tap **Save**.

## Select mode: acting on several recordings

Tap **Select** above the list, then tick recordings. The bar at the bottom offers:

- **Export:** a ZIP of all of them in the format you choose. See [Bulk export](sharing-and-exports.md#bulk-export).
- **Archive** (or **Move to library** in the Archived view).
- **Delete:** tap once, then again to confirm.

**Cancel** leaves Select mode.

## Archiving

**Archive** takes a recording out of your library list without deleting anything, like archiving an email in Gmail.

- Archived recordings still turn up in **search**, and Ask, Daily Highlights, exports and the Claude connector still use them.
- See them under **Archived · N** at the bottom of the list. **‹ Library** goes back.
- To bring one back: **Move to library** on the recording, **Select → Move to library**, or swipe it right in the Archived view.

## Swiping (phone and tablet)

In the list, swipe a recording sideways:

| Swipe | Default | Colour |
|---|---|---|
| Right → | **Archive** (in Archived: **Move to library**) | Green |
| ← Left | **Delete** (to Trash) | Orange |

- Swipe past about a third of the width, or flick, to do it. A shorter swipe springs back. Scrolling up and down works as usual.
- Every swipe shows a message with **Undo** for a few seconds.
- Choose what each direction does, or turn one off, in **Settings → Account → Swipe actions** (Archive, Delete or Nothing).

## Deleting and Trash

Delete a recording with 🗑 on its page, by swiping left, or several at once with **Select → Delete**. A message with **Undo** appears for a few seconds.

Deleted recordings go to **Trash** (bottom of the list) for 30 days (`TRASH_DAYS`). In Trash you can:

- **Restore** a recording, with everything: summaries, speaker names, action items, infographics, share links.
- **Delete forever** one recording, or **Empty Trash**. Its files, chats, share links and learned voiceprints are removed.

Good to know:

- **Only your server is affected.** Pocket's API can't delete recordings, so it stays in your Pocket account. Pocket Library remembers what you deleted and won't download it again, even on a full sync.
- Changed your mind after deleting for good? It's listed under **Deleted for good** in Trash. **Sync again from Pocket** downloads it again (not possible for uploads).
- Recordings you delete in the Pocket app are moved to `data/users/<you>/deleted/` on the server, never removed.

## Screen and layout

- Light and dark mode follow your device.
- On desktop, the list stays on the left and the recording on the right. On a phone, **‹ Library** (or the back gesture) returns to the list.
