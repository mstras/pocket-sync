# Task and notes apps

Send a recording's action items to your task app, or a summary page to your notes app, by hand or automatically for every new recording.

| App | Kind | What gets sent |
|---|---|---|
| Todoist | Tasks | One task per action item |
| Google Tasks | Tasks | One task per action item |
| Linear | Tasks | One issue per action item |
| Asana | Tasks | One task per action item, assigned to you |
| ClickUp | Tasks | One task per action item |
| Notion | Notes | One page per recording: the summary plus a to-do list |
| Google Keep | Notes | One note per recording: a checklist, or the summary |

Each task's description says which recording it came from, with a link back to it (when the public URL is set in Settings → Server), and the owner when one was named.

Connections are per user, in **Settings → Task & notes apps**. Tokens are stored in `state.db`.

## Connecting each app

### Todoist

1. In Todoist: **Settings → Integrations → Developer**, copy the **API token**.
2. Paste it in Pocket Library and pick a **Project** (optional; the Inbox otherwise).

### Google Tasks

An admin sets this up once:

1. In [Google Cloud Console](https://console.cloud.google.com/), create a project, enable the **Google Tasks API**, and create an **OAuth client ID** of type **Web application**.
2. Add the redirect URI shown in Pocket Library's **Settings → Google** (it ends in `/api/integrations/google/callback`).
3. Paste the **Client ID** and **Client secret** in **Settings → Google** and **Save**.

Then each user clicks **Connect with Google**, signs in and allows access, and picks a **Task list** (optional). Until an admin has done this, the card says **Needs admin setup**.

If your OAuth consent screen is in *Testing* mode, add each user's Google account as a test user, or publish the app.

### Linear

1. In Linear: **Settings → Account → Security & access → Personal API keys**, create a key.
2. Paste it and pick a **Team**.

### Asana

1. In Asana: **My settings → Apps → Developer apps**, create a **Personal access token**.
2. Paste it, pick a **Workspace**, and optionally a **Project**.

### ClickUp

1. In ClickUp: **Settings → Apps**, copy your **API token** (starts with `pk_`).
2. Open the list you want in ClickUp and paste its URL (or ID).

### Notion

1. Go to [notion.so/profile/integrations](https://www.notion.so/profile/integrations), create a **New integration** and copy its secret.
2. In Notion, open your database as a full page, choose **⋯ → Connections** and add the integration. Without this, Notion refuses access.
3. Paste the secret and the database's URL in Pocket Library.

Each recording becomes a page titled with the recording's name, containing the summary and a to-do list of action items.

### Google Keep

Google only offers the Keep API to **Google Workspace** accounts, not personal Gmail.

An admin sets this up once:

1. In Google Cloud Console, enable the **Google Keep API** and create a **service account**. Download its JSON key.
2. A Workspace super admin opens **Admin console → Security → Access and data control → API controls → Domain-wide delegation**, adds the service account's client ID, with the scope `https://www.googleapis.com/auth/keep`.
3. Paste the JSON key in Pocket Library's **Settings → Google** and **Save**.

Then each user enters their **Workspace email** in Settings → Task & notes apps.

## Sending

- **One item:** on the Summary tab, use the send button on an action item.
- **All items:** **Send all** under the action items, or **Send** in the recording's header, then pick the app.
- A label on each item shows where it has been sent. **Nothing is sent twice**: sending all again skips items already in that app, and items you've ticked off aren't sent.

## Sending automatically

On an app's card, turn on **Send new action items automatically** (task apps) or **Send a page for every new recording automatically** (Notion and Keep). Each new recording is then sent as soon as it arrives. Like the other automations, this only applies to recordings made **after** you turn it on.

If Pocket found no action items in a recording and AI is set up, Pocket Library runs **Find with AI** first, so there's something to send.

## Disconnecting

**Disconnect** on an app's card removes the saved token. Tasks already sent stay in the app.
