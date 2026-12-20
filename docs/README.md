# pocket-sync documentation

pocket-sync copies your Pocket AI recordings to your own server and adds **Pocket Library**, a web app for desktop and phone with summaries, AI search, speaker recognition, sharing, exports and more. These guides cover installing it, running it, and using every feature.

## Getting started

| Guide | What's in it |
|---|---|
| [Installation](install.md) | Requirements, Docker Compose, reverse proxy, first sign-in, connecting Pocket, instant sync, updating, backups |
| [Configuration](configuration.md) | Every `.env` setting, and which settings live in the app instead |
| [Users and administration](admin.md) | Accounts, admins, the admin-only settings, updates, the sync token |

## Using Pocket Library

| Guide | What's in it |
|---|---|
| [The library](library.md) | Browsing, search, filters, the recording page, the player, renaming, Select mode, archiving, swiping, Trash |
| [AI features](ai.md) | Setting up Gemini or Ollama, summaries and templates, Ask, Deep Research, infographics, action items, Gemini transcripts, automations |
| [People and voices](people-and-voices.md) | Speaker names, voice recognition, the People list |
| [Phone and uploads](phone-and-uploads.md) | Sending audio from iPhone and Android share sheets, uploading on the web, how uploads are transcribed |
| [Sharing and exports](sharing-and-exports.md) | Share links, exporting single recordings and bulk ZIPs |
| [Email and Daily Highlights](email-and-highlights.md) | Summary emails and the daily digest |
| [Task and notes apps](apps.md) | Sending action items to Todoist, Google Tasks, Linear, Asana, ClickUp, Notion and Google Keep |
| [Claude connector](claude.md) | Searching your recordings from Claude |

## Reference

| Guide | What's in it |
|---|---|
| [API](api.md) | Every endpoint |
| [Data and privacy](data-and-privacy.md) | What's stored where, what leaves your server, backups |
| [Troubleshooting](troubleshooting.md) | Common problems and fixes |

## Conventions

- `pocket.example.com` stands for your own Pocket Library address. Replace it with yours.
- **Settings → X** means: click your initials (top right), then the **X** page in the Settings menu.
- Pages marked *(admin)* are only visible to admins.
