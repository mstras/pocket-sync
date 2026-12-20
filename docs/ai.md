# AI features

Pocket Library gives you Pocket Pro-style AI on your own server: summaries from 90 templates, Ask across your library, Deep Research, infographics, speaker names, action items and Daily Highlights. Every feature runs on **Gemini** or your own **Ollama**, and you pay nothing extra beyond your Gemini usage.

## Setting up AI *(admin)*

Open **Settings → AI**.

### Gemini

1. Get an API key at [Google AI Studio](https://aistudio.google.com/apikey).
2. Set `GEMINI_API_KEY` in `.env` and restart (`docker compose up -d`).
3. Optionally set the model (`GEMINI_MODEL`, default `gemini-2.5-flash`) in `.env` or in Settings → AI.

Gemini reads long recordings in one pass, and it's the only provider that can **transcribe audio** (uploads and Gemini transcripts).

### Ollama

1. Run Ollama somewhere Pocket Library can reach, and pull a model, for example `ollama pull llama3.1:8b`.
2. In **Settings → AI**, enter the URL (for example `http://ollama:11434`, or `http://192.168.1.20:11434`) and the model.
3. Press **Test**.

Ollama is free and keeps everything on your network. Long recordings are condensed in chunks first, so it's slower and less precise than Gemini. Bigger models and a larger `OLLAMA_NUM_CTX` help.

### Choosing per feature

For each feature, pick Gemini or Ollama: summaries, speaker names, Ask, Deep Research, infographics, Daily Highlights and action items. For example, use Ollama for speaker names and action items, and Gemini for Deep Research. **Test** buttons check that each provider answers.

### When Gemini is busy

When Gemini answers 503 ("high demand") or 429 (rate limit), Pocket Library:

1. retries with increasing waits (`GEMINI_RETRIES`, default 4);
2. tries your **fallback models** (`GEMINI_FALLBACK_MODELS`, default `gemini-3.5-flash-lite`);
3. uses **Ollama**, if one is set up (`FALLBACK_TO_OLLAMA`).

The progress line shows which step it's on. These can also be changed in Settings → AI.

## Summaries and templates

Pocket's own summary is always kept. **New summary** on a recording writes another one from a template, shown as its own tab. Write as many as you like; each is saved in `summaries/` next to the recording.

**90 built-in templates in 12 categories:**

| Category | Templates |
|---|---|
| General | Smart summary, Brief (3 bullets), TL;DR, Detailed notes, Outline, Timeline, Q&A, Key quotes, Action items only, Decisions log, Follow-up email, Explain simply, Glossary of terms, Topics & tags, Tone & sentiment, English summary (any language) |
| Meetings | Meeting minutes, Daily stand-up, 1:1 meeting, Retrospective, Planning session, Brainstorm, Board meeting, All-hands / town hall, Project kickoff, Status update, Workshop, Panel / debrief |
| Sales | Sales call, Discovery call, BANT qualification, MEDDIC, Product demo, Negotiation, Partnership call, CRM note, Objection handling, Investor pitch / meeting |
| Lending & finance | Loan / borrower call, Broker call, Term sheet review, Credit discussion, Earnings / financial update, Budget review, Compliance review |
| Customers | Customer call, Support call, QBR / account review, Customer onboarding, Churn / cancellation, User feedback session |
| People | Job interview, Interview scorecard, Performance review, Exit interview, Coaching session, Reference check |
| Product & engineering | Product requirements, Technical design review, Bug triage, Incident review, Sprint review, Roadmap discussion, User research, Homelab / IT session |
| Legal & professional | Legal consultation, Contract discussion, Deposition / testimony notes, Client consulting session, Real estate / property |
| Health | Doctor visit notes, SOAP note, Training / fitness session |
| Learning | Lecture notes, Study guide, Flashcards, Book / reading discussion, Podcast / episode notes, Webinar / talk |
| Personal | Voice memo, Journal entry, Idea capture, To-do list, Family / household, Travel planning |
| Content | Blog post draft, LinkedIn post, Social thread, Newsletter section, Press / media interview |

The AI is told to use only what's in the recording and to write "Not discussed" rather than guess. Still, check anything important against the transcript.

### Your own templates

In **Settings → Summaries → My summary templates**:

1. Optionally pick a built-in to start from.
2. Give it a name and a category.
3. Describe the sections you want, for example: `## Attendees, ## Decisions, ## Action items as a checklist, ## Risks`.
4. **Save template.** It appears in **New summary** and in the automation and email lists.

Your templates are private to you.

## Automations

In **Settings → Summaries**, each user can turn on:

| Automation | What it does |
|---|---|
| **Name speakers automatically** | Names speakers on each new recording, by voice and from the conversation. See [People and voices](people-and-voices.md). |
| **Write this summary for every new recording** | Runs the template you choose as soon as a recording arrives. |
| **Make a Gemini transcript for every new recording** | A second transcript from Gemini, as well as Pocket's. |

Automations only run on recordings made **after** you switch them on, so connecting an account with years of history doesn't set off thousands of AI calls. To process older recordings, open them and use the buttons.

Related automations live on other pages: summary emails and Daily Highlights in [Email and Daily Highlights](email-and-highlights.md), and **Send automatically** in [Task and notes apps](apps.md).

## Gemini transcripts

Pocket's transcript is always saved. **Gemini transcript** on a recording (or the automation above) adds a second one from the audio, which is often better with accents, crosstalk and technical words. Switch between them on the Transcript tab. Both are searchable.

Needs the audio (`DOWNLOAD_AUDIO=true`) and a Gemini key. An admin can make it automatic for everyone with `TRANSCRIBE_WITH=gemini`.

## Action items

Under the summary is the action-item list:

- Items from Pocket's summary are shown first.
- **Find with AI** reads the transcript and adds items Pocket missed, with owner and due date where they were said. **Find again** re-runs it.
- Tick items off as you do them.
- **Send** one item, or **Send all**, to a connected task app. A label shows where each was sent. See [Task and notes apps](apps.md).

## Ask

**Ask** answers questions from your recordings, with citations.

- **On a recording** (the Ask tab): questions about that one recording.
- **Across your library** (**Ask** at the top): questions about everything, for example "What did I promise people this week?", "Which calls mentioned pricing?" or "What's still open from my meetings?". Pocket Library searches your recordings, picks the most relevant passages and answers from them.

Citations like `1 · 11:26` open the recording and play from that moment. Chats are saved in the sidebar, so you can come back to them; delete them there.

### Deep Research

Turn on **Deep Research** under the Ask box for bigger questions ("How has the Acme deal changed since September?"). It:

1. plans 4–6 searches;
2. reads the matching passages from across your library;
3. writes a report with findings, a timeline, open questions and citations.

It takes a minute or two; you can leave the page and come back.

## Infographics

The **Infographic** tab turns a recording into a one-page visual summary: key numbers, highlights, a timeline, a quote, the people involved and next steps. Press **Make an infographic** (or **Redo** for a new one), then print it or save it as PDF from your browser. Any Ask answer or Deep Research report can become one too: press **Infographic** under it.

## Daily Highlights

A digest of each day's recordings: what happened, decisions, and what's next. See [Email and Daily Highlights](email-and-highlights.md#daily-highlights).

## What gets sent to the AI

Only what a feature needs: transcripts and summaries for text features, and audio for Gemini transcripts and uploads. With Gemini, that text goes to Google under your API key's terms. With Ollama, nothing leaves your network. Voice recognition never uses either; it runs on your server. See [Data and privacy](data-and-privacy.md).
