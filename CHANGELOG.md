# Changelog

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
