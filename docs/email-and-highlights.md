# Email and Daily Highlights

## Setting up the email server *(admin)*

Open **Settings → Server** (Email server & public address):

| Field | Example |
|---|---|
| SMTP host | `smtp.gmail.com` |
| Port | `587` (STARTTLS) or `465` (SSL/TLS) |
| Security | STARTTLS, SSL/TLS or None |
| From address | `Pocket Library <you@gmail.com>` |
| Username / Password | Your mail account. For Gmail, use an [app password](https://myaccount.google.com/apppasswords), not your normal password. |
| Public URL | `https://pocket.example.com` |

The **public URL** is used for "Open in Pocket Library" links in emails and tasks, share links, phone setup and the Claude connector. Set it even if you don't use email.

Any SMTP service works: Gmail, Microsoft 365, Fastmail, Mailgun, Amazon SES, or your own server. The SMTP password is stored in `state.db`.

## Your email settings

Each user sets these in **Settings → Email & highlights**:

- **Your email address.**
- **Email me a summary of each new recording**, and which summary to send (defaults to the one in your automation, or Pocket's).
- **Write Daily Highlights every day**, **Email them to me**, the hour, and your time zone.
- **Send a test email** checks everything works.

## Summary emails

When a new recording arrives and summary emails are on, you get an email with:

- the title, time, length and who spoke;
- the summary you chose;
- the action items, as a checklist, if the summary doesn't already include them;
- a link to open it in Pocket Library (when the public URL is set).

If an automatic summary template is set, the email waits for that summary to be written, so you get it rather than Pocket's. Each recording is emailed once. If sending fails, it's tried again on the next sync.

Like the other automations, emails only go out for recordings made **after** you turned them on.

## Daily Highlights

A short digest of one day's recordings:

- a two- or three-sentence overview;
- **Highlights**: a line on each recording;
- **Decisions**, **Action items** (with owners), **People you talked to** and **Follow up tomorrow**.

Empty sections are skipped, and it only uses what's in your recordings.

### Automatic

With **Write Daily Highlights every day** on, they're written at the hour you chose (default 18:00) in your time zone, for that day. If **Email them to me** is on, they're emailed too. Days without recordings aren't emailed.

### On demand

Open **Highlights** at the top of the library, tap **Write highlights** and choose **Today** or **Yesterday**. Tick **Email it to me too** to send it.

The Highlights page lists past days. Each shows the recordings it covers; tap one to open it. The Claude connector can read your highlights too.

Daily Highlights need AI to be set up. See [AI features](ai.md).
