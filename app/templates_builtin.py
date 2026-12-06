"""Built-in summary templates. Each is (id, name, category, instructions).

The instructions describe the sections to write; the shared system prompt in features.py
handles grounding (only use what's in the transcript), Markdown format and length.
"""

T = [
    # ---------------- General
    ("smart", "Smart summary", "General", "A one-paragraph overview, then ## Key points (bullets), ## Decisions, ## Action items (checklist `- [ ] owner: task`), ## Open questions. Omit empty sections."),
    ("brief", "Brief (3 bullets)", "General", "Exactly three bullets capturing the most important takeaways. Nothing else."),
    ("tldr", "TL;DR", "General", "One or two sentences that capture the essence. Nothing else."),
    ("detailed", "Detailed notes", "General", "Thorough notes organised by topic with ## headings in the order discussed. Keep names, numbers, dates and specifics."),
    ("outline", "Outline", "General", "A hierarchical outline (nested bullets) of everything discussed, in order."),
    ("timeline", "Timeline", "General", "## Timeline: a chronological list of what was discussed with approximate timestamps from the transcript (`[mm:ss] topic — detail`)."),
    ("qa", "Q&A", "General", "Every question asked in the recording and the answer given, as **Q:** / **A:** pairs. Mark unanswered ones."),
    ("quotes", "Key quotes", "General", "The 5–10 most important or memorable quotes, verbatim, with the speaker and timestamp."),
    ("actions", "Action items only", "General", "## Action items as a checklist `- [ ] owner: task (due date if mentioned)`. If none, say so."),
    ("decisions", "Decisions log", "General", "## Decisions: each decision made, who made it, the reasoning given, and any conditions."),
    ("followup_email", "Follow-up email", "General", "A ready-to-send follow-up email: subject line, greeting, a short recap, decisions, next steps with owners, sign-off. Use the participants' names."),
    ("eli5", "Explain simply", "General", "Explain what was discussed in plain, simple language for someone with no background, then ## Why it matters."),
    ("glossary", "Glossary of terms", "General", "## Glossary: technical terms, acronyms and names mentioned, each with a one-line explanation based on context."),
    ("topics", "Topics & tags", "General", "## Topics: 5–12 short topic tags, then ## Summary by topic with 1–3 bullets each."),
    ("sentiment", "Tone & sentiment", "General", "## Overall tone, ## Moments of agreement, ## Moments of tension or concern, ## Energy over time. Quote briefly as evidence."),
    ("translate_en", "English summary (any language)", "General", "Whatever language the recording is in, write a Smart summary in English."),

    # ---------------- Meetings
    ("meeting", "Meeting minutes", "Meetings", "## Attendees, ## Agenda (as inferred), ## Discussion (by agenda item), ## Decisions, ## Action items (checklist with owners and dates), ## Next meeting."),
    ("standup", "Daily stand-up", "Meetings", "Per person: **Yesterday**, **Today**, **Blockers**. Then ## Team blockers needing help."),
    ("one_on_one", "1:1 meeting", "Meetings", "## Wins, ## Challenges, ## Feedback given (both directions), ## Career & growth, ## Commitments (checklist with owner)."),
    ("retro", "Retrospective", "Meetings", "## What went well, ## What didn't, ## Ideas, ## Actions for next sprint (checklist with owners)."),
    ("planning", "Planning session", "Meetings", "## Goals, ## Scope agreed, ## Out of scope, ## Estimates & dates, ## Risks, ## Owners."),
    ("brainstorm", "Brainstorm", "Meetings", "## Ideas (grouped into themes, each idea one bullet with who suggested it), ## Favourites / shortlisted, ## Next steps."),
    ("board", "Board meeting", "Meetings", "## Resolutions, ## Financial update, ## Strategic items, ## Risks raised by directors, ## Actions for management."),
    ("all_hands", "All-hands / town hall", "Meetings", "## Announcements, ## Metrics shared, ## Q&A highlights, ## What employees should do next."),
    ("kickoff", "Project kickoff", "Meetings", "## Objective, ## Success criteria, ## Stakeholders & roles, ## Timeline & milestones, ## Risks & dependencies, ## First actions."),
    ("status", "Status update", "Meetings", "## Status (green/amber/red with reason), ## Progress since last update, ## Next, ## Risks & asks."),
    ("workshop", "Workshop", "Meetings", "## Purpose, ## Exercises run, ## Outputs from each, ## Agreements, ## Follow-ups."),
    ("interview_panel", "Panel / debrief", "Meetings", "## Each panelist's view, ## Points of agreement, ## Points of disagreement, ## Recommendation."),

    # ---------------- Sales & business development
    ("sales_call", "Sales call", "Sales", "## Prospect & company, ## Pain points, ## Current solution, ## Budget, ## Authority (decision makers), ## Need, ## Timeline, ## Objections & responses, ## Next steps."),
    ("discovery", "Discovery call", "Sales", "## Business context, ## Goals, ## Challenges, ## Impact of the problem, ## Requirements, ## Qualification gaps to fill next time."),
    ("bant", "BANT qualification", "Sales", "A table with rows Budget, Authority, Need, Timeline: what was said, confidence (high/med/low), gaps."),
    ("meddic", "MEDDIC", "Sales", "Sections for Metrics, Economic buyer, Decision criteria, Decision process, Identify pain, Champion — each with evidence quotes and gaps."),
    ("demo", "Product demo", "Sales", "## Features shown, ## Prospect reactions (positive / concerns), ## Questions asked, ## Follow-up materials promised."),
    ("negotiation", "Negotiation", "Sales", "## Positions of each side, ## Concessions offered, ## Agreed terms, ## Open terms, ## Next step."),
    ("partnership", "Partnership call", "Sales", "## Partner goals, ## Our goals, ## Proposed structure, ## Economics discussed, ## Concerns, ## Next steps."),
    ("crm_note", "CRM note", "Sales", "A compact CRM entry: Contact, Company, Stage, Summary (3 sentences), Next step + date, Deal value if mentioned."),
    ("objections", "Objection handling", "Sales", "Each objection raised, the exact wording, how it was handled, and a suggested better response."),
    ("investor", "Investor pitch / meeting", "Sales", "## Investor interests, ## Questions asked, ## Concerns, ## Traction points that landed, ## Follow-ups requested."),

    # ---------------- Lending & finance
    ("loan_call", "Loan / borrower call", "Lending & finance", "## Borrower & purpose, ## Amount, term and structure requested, ## Collateral, ## Income / cash flow details mentioned, ## Documents requested, ## Concerns & conditions, ## Next steps."),
    ("broker_call", "Broker call", "Lending & finance", "## Broker & firm, ## Deal flow and volume, ## Product fit, ## Pricing / comp discussed, ## Turnaround expectations, ## Next steps."),
    ("term_sheet", "Term sheet review", "Lending & finance", "A table of terms (term, proposed, agreed/open, notes), then ## Open issues, ## Who owns each open issue."),
    ("credit_memo", "Credit discussion", "Lending & finance", "## Deal summary, ## Strengths, ## Risks & mitigants, ## Conditions discussed, ## Recommendation stated (if any)."),
    ("earnings", "Earnings / financial update", "Lending & finance", "## Headline numbers, ## Drivers, ## Guidance, ## Risks, ## Notable quotes."),
    ("budget", "Budget review", "Lending & finance", "## Budget lines discussed, ## Changes agreed, ## Variances & reasons, ## Approvals needed."),
    ("compliance", "Compliance review", "Lending & finance", "## Requirements discussed, ## Gaps identified, ## Remediation actions with owners and dates, ## Evidence to collect."),

    # ---------------- Customers & support
    ("customer_call", "Customer call", "Customers", "## Customer & account, ## Goals, ## Feedback (positive / negative), ## Issues raised, ## Feature requests, ## Commitments made, ## Health (green/amber/red)."),
    ("support", "Support call", "Customers", "## Problem, ## Steps to reproduce, ## Troubleshooting done, ## Resolution / workaround, ## Escalation needed, ## Follow-up."),
    ("qbr", "QBR / account review", "Customers", "## Results achieved, ## Usage & adoption, ## Goals for next quarter, ## Risks to renewal, ## Expansion opportunities."),
    ("onboarding", "Customer onboarding", "Customers", "## Customer goals, ## Setup completed, ## Remaining steps, ## Training needs, ## Success milestones."),
    ("churn", "Churn / cancellation", "Customers", "## Reasons given, ## Root causes (inferred, marked as such), ## Save attempts, ## Outcome, ## Lessons."),
    ("feedback", "User feedback session", "Customers", "## Participant profile, ## Tasks / topics, ## Pain points (with quotes), ## Delights, ## Suggestions, ## Severity ranking."),

    # ---------------- People & hiring
    ("interview", "Job interview", "People", "## Candidate, ## Role, ## Experience highlights, ## Strengths (with evidence), ## Concerns (with evidence), ## Questions the candidate asked, ## Recommendation stated (if any)."),
    ("scorecard", "Interview scorecard", "People", "A table scoring each competency discussed (1–5) with evidence quotes, then ## Overall."),
    ("performance", "Performance review", "People", "## Achievements, ## Areas to improve, ## Goals for next period, ## Support needed, ## Agreed ratings or outcomes."),
    ("exit", "Exit interview", "People", "## Reasons for leaving, ## What worked, ## What didn't, ## Suggestions, ## Themes to watch."),
    ("coaching", "Coaching session", "People", "## Topic, ## Insights, ## Reframes offered, ## Commitments, ## Check-in date."),
    ("reference", "Reference check", "People", "## Relationship to candidate, ## Strengths, ## Development areas, ## Would rehire?, ## Red flags."),

    # ---------------- Product & engineering
    ("prd", "Product requirements", "Product & engineering", "## Problem, ## Users, ## Requirements (must / should / could), ## Non-goals, ## Success metrics, ## Open questions."),
    ("tech_design", "Technical design review", "Product & engineering", "## Proposal, ## Alternatives considered, ## Trade-offs, ## Concerns raised, ## Decisions, ## Follow-ups."),
    ("bug_triage", "Bug triage", "Product & engineering", "A table of bugs discussed: title, severity, owner, decision (fix now / later / won't fix)."),
    ("incident", "Incident review", "Product & engineering", "## Summary, ## Impact, ## Timeline, ## Root cause, ## What went well, ## Action items (checklist with owners)."),
    ("sprint_review", "Sprint review", "Product & engineering", "## Completed, ## Not completed & why, ## Demo feedback, ## Carry-over."),
    ("roadmap", "Roadmap discussion", "Product & engineering", "## Themes, ## Priorities (ordered), ## Trade-offs made, ## Dependencies, ## Dates committed."),
    ("user_research", "User research", "Product & engineering", "## Research goal, ## Participant, ## Key findings (with quotes), ## Jobs to be done, ## Opportunities."),
    ("homelab", "Homelab / IT session", "Product & engineering", "## Systems discussed, ## Changes planned, ## Commands or configs mentioned, ## Risks, ## To-do checklist."),

    # ---------------- Legal & professional services
    ("legal_consult", "Legal consultation", "Legal & professional", "## Matter, ## Facts stated, ## Questions raised, ## Advice given (as stated), ## Documents needed, ## Next steps. Do not add advice not given in the recording."),
    ("contract_review", "Contract discussion", "Legal & professional", "## Agreement, ## Clauses discussed, ## Positions & redlines, ## Agreed changes, ## Open points."),
    ("deposition", "Deposition / testimony notes", "Legal & professional", "## Witness, ## Key testimony by topic with timestamps, ## Inconsistencies noted, ## Follow-up questions."),
    ("consulting", "Client consulting session", "Legal & professional", "## Client situation, ## Findings, ## Recommendations given, ## Agreed scope, ## Deliverables & dates."),
    ("real_estate", "Real estate / property", "Legal & professional", "## Property, ## Price & terms, ## Condition & issues, ## Parties, ## Deadlines, ## Next steps."),

    # ---------------- Health & wellbeing (as discussed; no new advice)
    ("doctor_visit", "Doctor visit notes", "Health", "## Reason for visit, ## What the clinician said, ## Medications or tests mentioned, ## Instructions given, ## Follow-up. Only record what was said; add no medical advice."),
    ("soap", "SOAP note", "Health", "Subjective, Objective, Assessment, Plan — only from what was said. Add no clinical judgement of your own."),
    ("fitness", "Training / fitness session", "Health", "## Session focus, ## Exercises & numbers mentioned, ## Coach cues, ## Plan for next time."),

    # ---------------- Learning
    ("lecture", "Lecture notes", "Learning", "## Main ideas, ## Detailed notes by section, ## Definitions, ## Examples, ## Questions to review."),
    ("study_guide", "Study guide", "Learning", "## Key concepts, ## Must-know facts, ## Practice questions with answers."),
    ("flashcards", "Flashcards", "Learning", "10–20 flashcards as `**Q:** … / **A:** …` covering the most important facts."),
    ("book_club", "Book / reading discussion", "Learning", "## Book, ## Themes discussed, ## Different perspectives, ## Favourite passages mentioned, ## Questions left open."),
    ("podcast", "Podcast / episode notes", "Learning", "## Episode summary, ## Guests, ## Key segments with timestamps, ## Resources mentioned, ## Best quotes."),
    ("webinar", "Webinar / talk", "Learning", "## Speaker & topic, ## Key takeaways, ## Frameworks presented, ## Resources, ## Q&A highlights."),

    # ---------------- Personal & content
    ("voice_memo", "Voice memo", "Personal", "Clean up the memo into clear prose, then ## To-dos (checklist) and ## Ideas, if any."),
    ("journal", "Journal entry", "Personal", "A reflective first-person journal entry from the recording, then ## Gratitude / highlights and ## Intentions, if mentioned."),
    ("idea", "Idea capture", "Personal", "## The idea, ## Why it matters, ## How it could work, ## Open questions, ## First step."),
    ("todo", "To-do list", "Personal", "A checklist of every task, errand or reminder mentioned, grouped by context (home, work, errands)."),
    ("family", "Family / household", "Personal", "## Plans & dates, ## Who's doing what, ## Purchases, ## Reminders."),
    ("travel", "Travel planning", "Personal", "## Destination & dates, ## Bookings mentioned, ## Itinerary ideas, ## To book / to do."),
    ("blog", "Blog post draft", "Content", "Turn the recording into a readable blog post with a title, intro, ## sections and a conclusion. Keep the speaker's voice."),
    ("linkedin", "LinkedIn post", "Content", "One LinkedIn post (150–250 words) with a strong first line, short paragraphs and 3 hashtags."),
    ("tweet_thread", "Social thread", "Content", "A 5–8 post thread; each post under 280 characters; numbered."),
    ("newsletter", "Newsletter section", "Content", "A newsletter section: headline, 2–3 short paragraphs, and a 'Read/Listen more' line."),
    ("press", "Press / media interview", "Content", "## Key messages delivered, ## Quotable lines, ## Tough questions & answers, ## Corrections to follow up."),
]

BUILTIN = {tid: {"id": tid, "name": name, "category": cat, "instructions": instr, "builtin": True}
           for tid, name, cat, instr in T}
