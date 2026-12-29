# Phone and uploads

Any audio file can go into your library, not just Pocket recordings: voice memos, WhatsApp voice notes, calls from another recorder app, files on your computer. Uploads are transcribed with **Gemini** automatically, with speakers told apart, and then get everything a Pocket recording gets: summaries, Ask, speaker names, action items, exports, automations and the Claude connector.

Uploads are tagged **Uploaded** and stay on your server; they aren't added to your Pocket account.

| | Appears in the share sheet as | Signs in with |
|---|---|---|
| **iPhone / iPad** | **Send to Pocket Library** (a Shortcut) | An upload token |
| **Android** | **Pocket Library** (the installed web app) | Your normal sign-in |
| **Android, other browsers** | The name you give it (HTTP Shortcuts app) | An upload token |
| **Computer** | The upload button, or drag and drop | Your normal sign-in |

## Before you start

- **https.** Your phone must reach Pocket Library over https through your reverse proxy (for example `https://pocket.example.com`). Phones won't install web apps or send files to plain http addresses.
- **Gemini.** An admin must set `GEMINI_API_KEY`. Ollama can't transcribe audio.
- **The public address.** An admin should set it in **Settings → Server**, so the setup links point to the right place.
- **Proxy sign-in.** If Pangolin, Authelia or Cloudflare Access protects the site, let `/api/upload` through. See [Installation → If your proxy has its own sign-in](install.md#if-your-proxy-has-its-own-sign-in-pangolin-authelia-authentik-cloudflare-access).

## Upload tokens

The iPhone Shortcut and HTTP Shortcuts sign in with an **upload token**.

1. Open **Settings → Share from your phone** and tap **Create upload token**.
2. Copy it right away. It starts with `psk_` and is only shown once.

Upload tokens can **add** recordings, nothing else: they can't read, change or delete anything. Each phone can have its own. If a phone is lost, **Revoke** its token on the same page.

## iPhone and iPad

iOS doesn't let web apps appear in the share sheet, so a Shortcut does the upload.

### One-tap setup (recommended)

1. On your iPhone, open Pocket Library in Safari and go to **Settings → Share from your phone** (or open `https://pocket.example.com/#settings/phone`).
2. Tap **Set up on this iPhone**. This creates an upload token, copies your personal Shortcut URL, and opens the Shortcut.
3. On the **Add Shortcut** screen, tap the box, choose **Paste**, then tap **Add Shortcut**.

The [shared Shortcut](https://www.icloud.com/shortcuts/a5d4d41806b94f86ab544872dd48f1e6) is the same for everyone and contains no address or token; the URL you paste is what makes it yours.

### Build it yourself

1. In Pocket Library, tap **Create upload token** and copy the **Shortcut URL**. It includes your token.
2. In the **Shortcuts** app, tap **+** and name it **Send to Pocket Library**.
3. Tap **ⓘ** and turn on **Show in Share Sheet**. Tap the **Receive … input from Share Sheet** line and choose only **Media** and **Files**.
4. Add **Get Contents of URL** and paste your Shortcut URL. Tap **Show More**: **Method** `POST`, **Request Body** `Form`, then **Add new field → File** with key `file` and value **Shortcut Input**.
5. Optionally add **Get Dictionary Value** (`message` in *Contents of URL*) and **Show Notification** with the result, to see "Uploaded …" or any error after each share.
6. Tap **Done**.

To keep the token out of the URL, use `https://pocket.example.com/api/upload` and add a header `Authorization` with value `Bearer psk_…`. Either way, tokens are hidden from Pocket Library's logs.

### Using it

In **Voice Memos**, select a recording, tap **⋯ → Share** and choose **Send to Pocket Library**. It also works from **Files**, **WhatsApp** (press and hold a voice note → **Forward → Share**) and most recorder apps. The first time, iOS asks to let the Shortcut connect to your server: choose **Always Allow**.

The recording appears in your library straight away with a **Transcribing…** banner.

### Publishing your own Shortcut

The shared Shortcut link is built in. If you'd rather publish your own (for the person running the server):

1. In **Shortcuts**, tap **+**, name it **Send to Pocket Library**, tap **ⓘ** and turn on **Show in Share Sheet**. Set the input to **Files** and **Media** only.
2. Add **Text** containing `paste-your-url-here`.
3. Add **Get Contents of URL**, set the URL to the **Text** variable, then **Show More**: Method `POST`, Request Body `Form`, **Add new field → File**, key `file`, value **Shortcut Input**.
4. Add **Get Dictionary Value** for `message` in *Contents of URL*, then **Show Notification** with *Dictionary Value*.
5. Tap **ⓘ → Setup** (Import Questions on some iOS versions) → **Add Question**, choose the **Text** action, and ask "Paste your Shortcut URL from Pocket Library". Tap **Done**.
6. Tap the share icon → **Copy iCloud Link** and set it as `IOS_SHORTCUT_URL` in `.env`.

## Android

### Install the app (recommended)

1. On your phone, open your Pocket Library address in **Chrome** and sign in.
2. Tap **⋮ → Add to Home screen → Install** (some phones say **Install app**).
3. Open the installed app once.
4. In your recorder, **Files**, **Google Recorder** or **WhatsApp** (press and hold a voice note → **Share**), tap **Share** and choose **Pocket Library**.

It opens on the new recording while it's transcribed. It uses your normal sign-in, so no token is needed. If you're signed out, it asks you to sign in and share again.

Not in the share sheet? Check you opened it over **https**, that you installed it (not just a bookmark) and opened it once. After an upgrade, uninstalling and installing again refreshes it.

### HTTP Shortcuts (Firefox, Samsung Internet, or no install)

The free, open-source **HTTP Shortcuts** app (Google Play or F-Droid) does the same with an upload token:

1. Create a **Regular Shortcut** named **Pocket Library**.
2. **Basic Request Settings:** method **POST**, URL `https://pocket.example.com/api/upload`.
3. **Request Headers:** `Authorization` = `Bearer psk_…`.
4. **Request Body:** **Form Data (multipart)** with a **File** parameter, key `file`.
5. **Trigger & Execution Settings:** allow receiving files shared from other apps.
6. **Response Handling:** show the response as a message (optional).

## On a computer

Click the **upload** button (↑) next to sync, or drag one or more audio files onto the page.

## How transcription works

- Only recordings **without a transcript** are transcribed. Pocket recordings already have Pocket's transcript and aren't sent.
- If Gemini is busy it retries and uses your fallback models. If it still fails, the recording shows **Not transcribed yet** with the error and **Try again**.
- Uploads waiting when the server restarts are picked up again.
- Sharing the same file twice keeps the first copy.
- **Uploads get a title like Pocket's.** Once transcribed, an upload is named from what was said, in a few words (for example "Kitchen Renovation Timeline and Costs"), instead of its file name. Choose how in **Settings → Summaries → Name uploaded recordings**:
  - **Write a title, like Pocket** (default).
  - **Only for made-up file names**: names like "New Recording 14", "AUD-20261214-WA0003", or iPhone Voice Memos' place-and-time names ("Cal Kitchen, Dec 27, 2026 at 4:56 PM", "249 Broad St").
  - **Keep the file name.**

  A title you type when uploading is always kept, and the file name stays searchable. **Write titles for earlier uploads** on the same page names uploads that still carry their file name, leaving names you typed or changed alone. You can [rename](library.md#renaming-a-recording) any recording, and **✨ Suggest** in the rename box writes a title for you to keep or edit.
- **The recording keeps its original date**, not the day you shared it. Pocket Library looks, in order, at:
  1. a date sent with the upload (`recorded_at`, see the [API](api.md#uploads));
  2. the date stored in the file: iPhone Voice Memos and most recorder apps (MP4 creation time), WAV broadcast dates, and ID3 or Vorbis date tags;
  3. a date in the file name, such as `WhatsApp Ptt 2026-12-14 at 10.02.11`, `AUD-20261214-WA0003` or `Recording_20261214_100211`, read in your time zone;
  4. the file's last-modified time, for files uploaded from a computer;
  5. otherwise, the time of upload.

  The upload message says when a date was taken from the file. Uploads made before 1.6.3 were re-dated the same way once, when you updated.
- Supported: m4a, mp4, m4b, mp3, wav, ogg, oga, opus, flac, aac, aiff, webm, 3gp and amr. Maximum 500 MB (`UPLOAD_MAX_MB`).

For problems, see [Troubleshooting → Phone uploads](troubleshooting.md#phone-uploads).
