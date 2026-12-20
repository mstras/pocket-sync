# Users and administration

## Accounts

- Everyone signs in with a **username and password**. Passwords are stored as scrypt hashes, and sessions last `SESSION_DAYS` (default 30).
- **Each person has a separate library.** They connect their own Pocket account and see only their own recordings, chats, summaries, people, links and app connections.
- **Change your password** in **Settings → Account → Password**. Changing it signs you out everywhere else.
- After 10 wrong passwords from the same address within 10 minutes, sign-in is paused for that address.

## Managing users *(admin)*

In **Settings → Users**:

- **Add user:** pick a username and a starting password (at least 8 characters), and tell them. They can change it after signing in.
- **Reset password:** sets a new password and signs that user out everywhere.
- **Make admin / Remove admin:** admins see the admin pages in Settings. You can't change your own admin rights or remove yourself, so there's always at least one admin.
- **Remove:** deletes the account. Their files aren't deleted; they move to `data/removed-users/` in case you need them.

## Admin settings

| Page | What you set |
|---|---|
| **AI** | Gemini key status, model and fallbacks, Ollama URL and model, which provider each feature uses, **Test** buttons. See [AI features](ai.md#setting-up-ai-admin). |
| **Server** | The **public address** (used in emails, share links, phone setup and the Claude connector) and the **SMTP email server**. See [Email and Daily Highlights](email-and-highlights.md#setting-up-the-email-server-admin). |
| **Google** | A Google OAuth client for Google Tasks, and a Workspace service account for Google Keep. See [Task and notes apps](apps.md). |

## Updates

**Settings → About** shows the installed version to everyone. Admins also see when a newer release is on GitHub:

- a dot on your avatar (top right) and next to **About**;
- "x.y.z available" at the bottom of the Settings menu;
- the release notes, how to update, and a **Check now** button on the About page.

The check is one anonymous request to `api.github.com` at most every six hours. Nothing about your server is sent. Turn it off with `UPDATE_CHECK=false`. To update, see [Installation → Updating](install.md#updating).

## Syncing from scripts

Set `ADMIN_TOKEN` in `.env`, then:

```bash
curl -X POST -H "Authorization: Bearer $ADMIN_TOKEN" https://pocket.example.com/sync
curl -X POST -H "Authorization: Bearer $ADMIN_TOKEN" "https://pocket.example.com/sync?full=true"   # re-check all history
```

This syncs every connected user. Each user can also press the **sync** button (↻) in the library for their own account.

## Health check

`GET /healthz` returns `{"ok": true, "version": …, "users": …, "recordings": …}`, with no sign-in needed. Use it for uptime monitors and Docker health checks.
