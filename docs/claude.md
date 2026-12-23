# Claude connector

Pocket Library includes a read-only **MCP server** at `/mcp`, so Claude can search and read your recordings from any chat. Ask things like:

- "What did we decide about the budget last week?"
- "List everything I committed to in November."
- "Summarise my calls with Acme and what's still open."
- "Draft a follow-up email from Tuesday's meeting."

Claude cites the recordings it used by title and date, with timestamps and links back to Pocket Library.

## Requirements

- Claude connects from **Anthropic's cloud**, so `/mcp` must be reachable from the internet over **https on port 443**, through your reverse proxy.
- An admin should set the **public address** in **Settings → Server** so the right URL is shown.
- If your proxy has its own sign-in (Pangolin, Authelia, Authentik, Cloudflare Access), let these paths through without it. Pocket Library checks its own tokens on them.

  | Path | Purpose |
  |---|---|
  | `/mcp` | The connector |
  | `/oauth/*` | Claude's sign-in |
  | `/.well-known/*` | How Claude finds the sign-in |

## Claude app (iPhone, Android, desktop), claude.ai, and ChatGPT

1. In Pocket Library, open **Settings → AI connectors (Claude & ChatGPT)** and copy the **Connector URL** (for example `https://pocket.example.com/mcp`).
2. **In Claude:** open **Settings → Connectors → Add custom connector**, name it **Pocket Library**, paste the URL, tap **Add**, then **Connect** and **Allow**.
3. **In ChatGPT:** open **Settings → Connectors** (or Apps & Connectors), add an MCP connector with the same URL and **OAuth** authentication, and tap **Allow**.
4. Turn the connector on in a chat and ask about your recordings.

That's it. Claude registers itself and renews its own sign-in. You approve once.

On Team and Enterprise plans, an organisation owner may need to add the connector first, or allow custom connectors.

### Connected apps

**Settings → Claude connector → Connected apps** lists each Claude connection, when it connected and when it was last used. **Disconnect** cuts it off immediately (tap twice to confirm). To use it again, tap **Connect** in Claude.

## Claude Code, Claude Desktop config and other MCP apps

For apps that take a fixed token instead of signing in:

1. In **Settings → Claude connector**, open **Claude Code, Claude Desktop config, or other MCP apps (token)**.
2. Give the token a name and tap **Create token**. Copy it now; it's only shown once.
3. Configure your app with the URL and the header `Authorization: Bearer psk_…`.

Claude Code:

```bash
claude mcp add --transport http pocket-library https://pocket.example.com/mcp \
  --header "Authorization: Bearer psk_…"
```

A JSON config (Claude Desktop and most MCP apps):

```json
{
  "mcpServers": {
    "pocket-library": {
      "type": "http",
      "url": "https://pocket.example.com/mcp",
      "headers": { "Authorization": "Bearer psk_…" }
    }
  }
}
```

Tokens don't expire. **Revoke** one in the same place when you no longer need it.

## What Claude can do

Every tool is **read-only**. Claude can't change, send or delete anything.

| Tool | What it does |
|---|---|
| `search_recordings` | Full-text search, with optional date range, tag and speaker filters |
| `list_recordings` | Browse by date, tag or speaker |
| `get_recording` | One recording's summary, action items and transcript |
| `get_transcript` | Page through a long transcript |
| `get_action_items` | Action items across recordings, open ones by default |
| `get_daily_highlights` | Your Daily Highlights |
| `library_overview` | Number of recordings and hours, date range, top tags and speakers |
| `list_people` | People directory with notes and recording counts |
| `get_person_history` | Recordings and open action items for a specific person (great for meeting prep) |
| `get_recording_notes` | Your private notes, custom tags and pinned status for a recording |

Built-in MCP **Prompts** are also available: `meeting_prep`, `weekly_recap`, and `open_commitments`.

Claude sees what you see: your own names for recordings and speakers, archived recordings included, Trash excluded.

## Security

- Each connection reads **only its owner's library**.
- Claude signs in with **OAuth 2.1** and PKCE. Access tokens last 24 hours; Claude renews them with a refresh token that lasts 180 days and changes each time it's used.
- Tokens are stored as SHA-256 hashes, never in plain text.
- Upload tokens (for phones) can't be used here, and connector tokens can't upload.
- Disconnecting or revoking takes effect on the next request.

## If it doesn't work

| Claude says | Likely cause |
|---|---|
| "Couldn't register with the sign-in service" | A proxy sign-in is blocking `/oauth/*` or `/.well-known/*`. Let them through. |
| The sign-in page shows your proxy's login | Same: `/oauth/authorize` must reach Pocket Library. |
| "Error connecting" or a timeout | `/mcp` isn't reachable from the internet, or isn't https on port 443. |
| Connected, but finds nothing | The account you approved with has no recordings, or Pocket isn't connected yet. |

More in [Troubleshooting](troubleshooting.md#claude-connector).
