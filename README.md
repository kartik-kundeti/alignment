# CommsAlign

CommsAlign is a communication analytics prototype for managers, built for the Gallup sponsored case competition in GW's DNSC 6317 Business Analytics Practicum. It has two tools that share one research base.

- **Message Coach (Tool 1)** scores a manager's written message against a research based rubric, writes two improved versions and scores them, and lets the manager refine the chosen version by chatting with a coach agent. It covers two message types, task instructions and performance feedback.
- **Team Diagnostic (Tool 2)** reads Q12 survey results (simulated, or a survey file the user uploads) at team, department and company level, flags the communication areas where a team falls short, explains the research behind each area, answers questions through a chat agent, and drafts an action plan for the team conversation.

The product contains two agents, in the sense that the model chooses its own steps: "Talk to the coach" in Message Coach and "Ask your data" in Team Diagnostic. Everything else uses the model inside fixed workflows or not at all.

All survey data in this repository is simulated. Every score, flag and suggestion is decision support for a manager. None of it is a validated diagnosis, and nothing in the product claims that one thing causes another.

---

## Contents

1. [Quick start](#1-quick-start)
2. [System architecture](#2-system-architecture)
3. [Tool 1, Message Coach](#3-tool-1-message-coach)
4. [Research based scoring rubrics](#4-research-based-scoring-rubrics)
5. [LLM as judge implementation](#5-llm-as-judge-implementation)
6. [Research retrieval and message rewriting](#6-research-retrieval-and-message-rewriting)
7. [Tool 2, Team Diagnostic](#7-tool-2-team-diagnostic)
8. [The Team Diagnostic agent ("Ask your data")](#8-the-team-diagnostic-agent-ask-your-data)
9. [Team action plan](#9-team-action-plan)
10. [Research library](#10-research-library)
11. [Survey data](#11-survey-data)
12. [Privacy and evidence validation](#12-privacy-and-evidence-validation)
13. [Testing, debugging and results](#13-testing-debugging-and-results)
14. [Deployment](#14-deployment)
15. [Repository layout](#15-repository-layout)
16. [Limitations and open items](#16-limitations-and-open-items)

---

## 1. Quick start

### Requirements

- Python 3.12 (3.11 also works)
- Node.js 20.19 or later, for building the website
- Access to the GW provided Azure OpenAI deployment, for the parts that call the model

### Install and run locally

```sh
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt        # Windows; use .venv/bin/pip on macOS or Linux
cd frontend
npm ci
npm run build                                         # builds the website into frontend/dist
cd ..
.venv/Scripts/python -m uvicorn backend.main:app --port 8000
```

Open http://localhost:8000. The FastAPI server serves both the API and the built website.

### Model settings

Copy `.env.example` to `.env` and fill in the GW Azure values. The file is git-ignored and must never be committed.

| Variable | Meaning |
|---|---|
| `GW_AZURE_OPENAI_KEY` | API key for the GW Azure OpenAI resource |
| `GW_ENDPOINT` | Endpoint URL of that resource |
| `GW_API_VERSION` | Azure OpenAI API version |
| `GW_MODEL` | Deployment name of the model (GPT-5.4 in this project) |
| `GW_REASONING_EFFORT` | Optional, defaults to `medium` |

Team Diagnostic's charts, grids and PDF briefs work without these settings. Message Coach, the chat agent and the action plan's starter ideas need them.

### Run the tests

```sh
.venv/Scripts/python -m pytest -q
```

The test suite needs no model key. Where needed, it replaces the model with a scripted stand-in (section 13).

---

## 2. System architecture

### Overview

```
                         Browser (React website)
          Home | Team Diagnostic | Message Coach | Research
                                 |
                                 |  JSON over HTTP (/api/...)
                                 v
                      FastAPI server (backend/main.py)
     +---------------------+-----------------------+----------------------+
     |                     |                       |                      |
 Tool 1              Tool 2 results          Agent and plan          PDF builder
 app/tool1/          app/organizational/     app/agent/              backend/report.py
 quick.py, versions  themes.py, upload.py    diagnostic_agent.py     (ReportLab)
 refine.py (agent)   (rules, resampling)     action_plan.py
     |                     |                       |
     |                     v                       v
     |            Simulated or uploaded   SQLite in memory (team level only)
     |            Q12 data (memory only)  Research search (app/research/)
     |                                         |
     v                                         v
 GW Azure OpenAI (GPT-5.4)          Gallup library + team evidence cards
 Responses API                      knowledge/gallup/passages.json
                                    knowledge/evidence_cards.json
```

### Components

| Layer | Technology | Role |
|---|---|---|
| Website | React 19, TypeScript, Vite, Tailwind CSS, ECharts | Pages, charts, chat panel, action plan, colour-blind mode |
| API | FastAPI (Python) | One server for every tool. It also serves the built website |
| Model | GPT-5.4 on GW's Azure OpenAI resource, through the Responses API | Type detection, judge, version writer, both agents, action plan starter ideas |
| Retrieval | BM25 keyword search in plain Python | Finds research passages for the agent and the action plan |
| Structured data | CSV files, plus an in-memory SQLite database built per question | Survey results; the agent's text-to-SQL runs against SQLite |
| Documents | ReportLab | PDF briefs and action plans |
| Hosting | Docker image on Render's free plan | Shared test link |

### How a request moves through the system

- **Message Coach.** The browser posts the draft to `/api/tool1/start`. The server detects the message type and reader, scores the draft with the judge, writes two versions in parallel and scores both (sections 3, 5 and 6), streaming each step to the page as it happens. Each chat message or quick button goes to `/api/tool1/refine`, where the coach agent edits, scores or replies and every edit is rescored.
- **Team Diagnostic.** The browser asks for a team, a department or the company. The server computes all results once when it starts, including 2,000 resamples per group for the gap test, and keeps them in memory, so each page load only reads them.
- **Ask your data.** The browser posts a question to `/api/agent/ask`. The server runs a tool-calling loop with the model (section 8) and returns the answer, the citations and every step taken.
- **Action plan.** `/api/plan/team/{id}` returns the fixed part of the plan straight away. `/api/plan/team/{id}/ideas` asks the model for starter ideas and checks them. `/api/plan/team/{id}/pdf` builds the PDF.

### API reference

| Method and path | Returns |
|---|---|
| `GET /api/tool2/overview` | Areas, rules, departments and teams |
| `GET /api/tool2/team/{team_id}` | One team's scores, focus areas and research |
| `GET /api/tool2/department/{dept}` | A department's results and a grid of its teams |
| `GET /api/tool2/company` | Company scorecard, department grid, company focus areas, every team |
| `GET /api/tool2/report/{kind}?id=` | PDF brief for a team, department or the company |
| `POST /api/tool1/start` | Detect type and reader, score the draft, write and score two versions (streamed) |
| `POST /api/tool1/score` | Score one draft with the judge |
| `POST /api/tool1/versions` | Write and score two versions for chosen dimensions (streamed) |
| `POST /api/tool1/refine` | One turn with the coach agent (streamed) |
| `POST /api/tool1/rescore` | Score an edited message |
| `POST /api/tool1/review`, `/coach`, `/coach/stream`, `/coach/continue` | Earlier flows, kept for evaluation scripts and not used by the page |
| `GET /api/tool2/template.csv` | Blank survey template |
| `POST /api/tool2/upload` | Upload a survey CSV, held in memory only |
| `POST /api/agent/ask` | The chat agent's answer, citations and steps |
| `GET /api/plan/team/{team_id}` | The fixed part of a team's action plan |
| `POST /api/plan/team/{team_id}/ideas` | Checked starter ideas, cached per team |
| `POST /api/plan/team/{team_id}/pdf` | The action plan as a PDF |
| `GET /api/research` | Rubric dimensions, evidence checklist and sources for the Research page |
| `GET /api/health` | Health check used by Render |

### Why the design looks like this

| Choice | Alternatives considered | Reason |
|---|---|---|
| Two tools reached from the site navigation | An LLM orchestrator that routes each request | Users already know which tool they need. A router would add a model call and a failure point without adding value. The two agents are where the model chooses its own steps |
| Judge separate from the writing calls | One call that scores and rewrites | Keeps scoring independent of writing and gives a before and after score for every version and edit |
| The label (Good, Borderline, Needs work) computed in Python | Letting the model decide the label | The label never depends on the model doing arithmetic |
| Keyword (BM25) search | Embedding search in a vector database | Repeatable, needs no extra service and is easy to test. The search function is isolated, so it can be swapped later |
| Rules plus resampling for Tool 2 flags | A trained model | Every flag can be explained in one sentence, and the course treats the LLM judge as the project's classifier |
| Team-level data only for the agent | Giving the agent the respondent file | Anonymity is enforced by what the agent can see, not by asking it to behave |

---

## 3. Tool 1, Message Coach

### What the user sees

Message Coach is one screen. The manager pastes a draft and clicks "Improve my message". A switch above the box lets the manager say whether the message is a task instruction or performance feedback, or leave the choice to the coach.

1. The server detects the message type and the reader's name, scores the draft with the judge (section 5), writes two improved versions in parallel, and scores both. Each step appears on the page as it happens. In testing the first full result took about 65 seconds.
2. The better version is shown first, with a one-line verdict comparing the draft with this version and a switch between Version A and Version B. One version is brief and direct and the other is fuller with context; both aim to fix every dimension that scored 3 or lower.
3. Details only the writer knows, such as a deadline, are filled with a **suggested value** marked as a suggestion (section 6). The manager taps a suggestion to confirm or change it, and copying warns about any suggestion not yet confirmed.
4. Quick buttons (Shorter, Friendlier, More formal) and a "Talk to the coach" chat refine the chosen version. Every edit is scored again.
5. "Why is this better?" shows each dimension by name with the draft's score and the version's score. "Change what to improve" lets the manager choose which dimensions the versions should focus on. If how-to information was not scored, the coach asks whether the task is new to the reader.

The session is kept in the browser tab, so switching views or refreshing loses nothing, and nothing is stored on the server.

### Where the model is used

The first part, from draft to two scored versions, is a **fixed workflow**: type detection, the judge, two writing calls and two more judge calls always run in the same order. The chat is an **agent**: for each request the model decides whether to edit the message, score it, or reply, using up to four tool calls, and the server rescores the message after any edit even if the model did not ask for a score. The quick buttons send their request through the same agent.

An earlier design, in which a coach agent chose between rewriting with blanks, asking the writer questions, scoring and finishing (`app/tool1/coach.py`), is still in the code with its tests but is no longer on the page. It was replaced after the professor's feedback on 2026-11-17, which asked that managers should not have to reconstruct the message themselves.

### Why these two message types

Task instructions and performance feedback have the largest bodies of workplace research that the team could open and read in full, and both bear directly on the Q12 items about knowing what is expected (Q01) and talking about progress (Q11). Other types, such as recognition notes, handoffs and change announcements, were considered and left for later.

### Code

| File | Purpose |
|---|---|
| `app/tool1/quick.py` | The one-screen flow: detect type and reader, judge, two versions |
| `app/tool1/versions.py` | Writes and scores the two versions; suggested values and their checks |
| `app/tool1/refine.py` | The "Talk to the coach" agent and the quick buttons |
| `app/tool1/judge.py` | The judge (section 5) |
| `app/tool1/cards.py` | Loads and retrieves evidence cards |
| `app/tool1/rubrics.py` | Loads the rubric files and applies the label rules |
| `app/tool1/rubrics/` | The approved rubrics, the source verification table and the list of unverified items |
| `app/tool1/coach.py`, `rewriter.py`, `pipeline.py` | Earlier coach agent and pipeline, kept for evaluation and tests |
| `app/tool1/llm.py`, `config.py` | The single place where the model is called; settings come from `.env` |
| `frontend/src/pages/MessageCoach.tsx` | The page |

---

## 4. Research based scoring rubrics

### Rules the team followed

- Every dimension, definition and scale description traces to a named source with a page locator, or is labelled **team judgment**.
- Sources were read in full. Each is listed with its DOI in `app/tool1/rubrics/sources_verification.md`.
- Anything that could not be verified is listed in `app/tool1/rubrics/not_verified.md`.
- The cut-offs that turn scores into a label have no research basis. They are labelled team judgment and were tested against human raters (section 13).

### Sources behind the rubrics

| ID | Source |
|---|---|
| S1 | Locke & Latham (2002), goal setting theory, *American Psychologist* |
| S2 | Hanke, Alikaj & Patel (2022), motivating language and feedback perceptions |
| S3 | Kluger & DeNisi (1996), meta-analysis of feedback interventions, *Psychological Bulletin* |
| S6 | Moon (2019), specificity of appraisal feedback |
| S7 | Su & Jiang (2023), positive feedback and performance |
| S8 | Li, Liu & Sun (2026), developmental feedback and creativity |
| S9 | Colquitt et al. (2001), organizational justice meta-analysis |
| S10 | Kleingeld, van Mierlo & Arends (2011), goal setting and group performance |
| S11 | Dirkmaat et al. (2023), non-binding target dates |
| G1 | Gallup's employee engagement hierarchy handout, used only for the wording of Q12 items |

Two sources from an early draft (Hattie & Timperley, 2007; Shute, 2008) were removed because they are classroom research, and every element that relied on them was rebased or relabelled.

### Task instruction rubric (v1.2)

| Code | Dimension | What it asks | Main sources |
|---|---|---|---|
| D1 | Outcome specificity | Does the message say what is to be produced, concretely enough that the reader could tell when it is done? | S1, S2 |
| D2 | Time frame | Does it say when the work is due, or give a time frame the reader can act on? | S1, S2 |
| D3 | Rationale | Does it say what the work feeds into, who will use it, or what depends on it? | S9, S2 |
| D4 | How-to information | When the task is new to the reader, does it say how to approach it or where to find out? | S1, S2 |
| D5 | Progress check | Does it say when or how progress will be reviewed? | S1 |

### Performance feedback rubric (v1.2)

| Code | Dimension | What it asks | Main sources |
|---|---|---|---|
| F1 | Task focus | Does the feedback address the work rather than the person? | S3 |
| F2 | Specificity | Does it say which part of the work it means and what is right or needs to change? | S6, S3 |
| F3 | Progress against a goal or standard | Does it relate the work to a goal, standard or earlier performance? | S1, S3 |
| F4 | Next step | Does it say what to do next, or give the correct version? | S3, S8 |
| F5 | No discouraging or self-threatening cues | Does it avoid wording that discourages, threatens self-esteem or compares the reader with coworkers? | S3 |

### Scale

Each dimension is scored 1 to 5. Every level has a written descriptor and one illustrative anchor message written the way people write at work. Each dimension also has a written N/A rule. For example, D4 applies only when the message signals that the task is new to the reader. A missing feature scores 1; N/A is only for a dimension that does not apply.

### Label rules (team judgment)

**Task instruction**

- **Good** needs D1 of 4 or more, D2 of 3 or more, no applicable dimension at 1, and a mean of 3.5 or more.
- **Needs work** applies when D1 is 2 or less, or when two or more applicable dimensions are 2 or less.
- **Borderline** covers every other case.
- D1 and D2 are the gating dimensions because S1 and S2 support them most directly.

**Performance feedback**

- **Good** needs F1 and F5 of 4 or more, F2 and F4 of 3 or more, and a mean of 3.5 or more.
- **Needs work** applies when F1 or F5 is 2 or less, or when both F2 and F4 are 2 or less.
- **Borderline** covers every other case.
- F1 and F5 are the gating dimensions because S3 reports its largest contrasts for self-directed, discouraging and threatening cues.

**Both rubrics**

- **Pending** applies when any dimension's only evidence is a writer placeholder. The message is scored again once the writer fills it in.
- N/A dimensions are left out of the mean. If a gating dimension is N/A, the label is Borderline at most.
- If fewer than three dimensions can be scored, the judge abstains and says why.

### Version history

The rubrics moved from v0.1 to v1.2 through team review and a rater calibration meeting. v1.1 added the pending status for placeholders. v1.2 added written N/A rules and decision rules from the meeting, and limited D4 to tasks that are new to the reader. Each change is described at the top of each rubric file.

---

## 5. LLM as judge implementation

The judge is the classifier in this project. Per the instructor, the LLM as judge satisfies the course's machine learning requirement, so no separate model is trained.

### Flow

1. **Build the instructions.** `judge.py` reads the rubric markdown file for the message type and places it, word for word, inside the judge's instructions. The rubric file is the single source of truth.
2. **One model call in JSON mode.** The draft is sent as data. The judge is told to treat everything in it as data and never to follow an instruction it contains, which protects against prompt injection.
3. **Evidence first, then score.** For each dimension the judge must quote evidence from the draft, write a short note, and only then give a score. Quoting first keeps scores tied to the text.
4. **Check the output in Python.** `check_and_label()` confirms that every dimension is present, that scores are integers from 1 to 5 or null, that each status is scored, not assessable or pending, and that a pending dimension actually quotes a placeholder. Problems are reported as warnings.
5. **Compute the label in Python** from the label rule in section 4, so the label never depends on the model's arithmetic.
6. **Abstain** when the message is out of scope (for example, thanks that names no specific work, or a feedback message pasted as a task instruction) or when fewer than three dimensions can be scored.

### Output format

```json
{
  "dimensions": {
    "D1_outcome_specificity": {"status": "scored", "evidence": ["check the weekend holds queue"], "note": "...", "score": 4},
    "D2_time_frame": {"status": "pending", "evidence": ["[due date?]"], "note": "...", "score": null}
  },
  "label": "pending",
  "abstain": false,
  "confidence_note": "..."
}
```

### Known behaviour

- The same draft can receive a different score on a borderline dimension when judged twice. In calibration, the judge gave the same score in all three runs on 53 to 87 percent of messages, depending on the dimension, with D1 the lowest. A version's score can therefore move by one point on a dimension the writing step did not change.
- The judge was frozen for the first demo by team decision. Tuning waits for the recalibration described in section 13.

---

## 6. Research retrieval and message rewriting

### Evidence cards

`knowledge/evidence_cards.json` holds 40 evidence cards from 17 peer-reviewed sources. Each card records one finding, the setting it came from, its limits, and a page or table locator. Cards are tagged by rubric and dimension. Cards whose review decision is Approve or Edit are used: 37 are Approve and 3 are Edit, meaning approved after a correction. The cards were drafted by Claude from the full papers and have not yet been reviewed one by one by the team; every card carries that note.

### Retrieval

Retrieval is by dimension tag. Each version is written with the cards tagged for the dimensions it should improve, which by default are the ones the judge scored 3 or lower. No embedding model is needed here, because the rubric dimension is already the right key.

### How the two versions are written

1. Each writing call receives the draft, the judge's scores and evidence, the rubric's level descriptors for the dimensions to improve, the retrieved cards, a style (brief and direct, or fuller with context) and whether the task is new to the reader.
2. Both versions aim to fix every chosen dimension, each leading with a different part of the selection. Each change names the cards behind it; the model never writes a citation itself.
3. A detail only the writer knows is written as a **suggested value** in the form `[[value|what it is]]`, for example `[[Friday 5 pm|due date]]`, at most four per version. The page shows it highlighted until the manager confirms or changes it.
4. The two versions are written and then scored in parallel, so waiting time is roughly one writing call and one judge call.

The team's original rule was that the rewriter never invents a fact and leaves a blank instead. After the professor's feedback the rule became that an invented detail is never presented as confirmed (DECISIONS.md H1 row 16).

### Checks after writing

- Card ids must be among those retrieved.
- The server finds dates, weekdays, times and numbers that are neither in the draft (or the manager's chat request) nor marked as suggestions, and sends the text back once to be marked. A rare leftover is shown as a warning. In the first live run the model wrote "by 1 pm today" as if it were confirmed; this check now catches such cases, and four later runs had no unmarked details.
- A version with more than four suggestions, or with old-style blanks, is sent back once to be fixed.
- Each version is scored by the same judge with the suggested values read as written.

---

## 7. Tool 2, Team Diagnostic

### What the user sees

- **Team view.** Headline numbers, a scorecard chart (the team as a filled dot, the company average as an open circle, a dashed line at 4), up to three focus areas with habits to practise and a question to ask the team, the research behind each area, the chat agent and the action plan.
- **Department view.** The same for the department's pooled results, plus a colour grid of its teams by area.
- **Company view.** A company scorecard showing the range from the lowest to the highest team, a grid of departments by area, company-wide focus areas, and a grid of every team.
- **PDF brief** for any team, department or the company.
- **Upload a survey.** An Upload button in the view bar accepts a CSV with one row per response (section 11). Every part of Team Diagnostic, including the agent and the action plan, then runs on the uploaded data, and a banner offers "Back to simulated data".
- **Colour-blind mode.** A switch in the header changes red and green to vermillion and blue across the whole site, using the Okabe and Ito palette.

### Which survey areas are in scope

The team's Tool 2 rubric (`data/organizational/communication_rubric.csv`) treats nine of the twelve Q12 items as communication related. An item can become a focus area only if the team's evidence checklist (section 12) rates its research Stronger or Moderate. Six items qualify.

| Item | Area | Evidence |
|---|---|---|
| Q01 | Knowing what is expected | Stronger |
| Q02 | Having the information and tools to do the work | Moderate |
| Q04 | Recognition for good work | Moderate |
| Q06 | Encouragement to grow | Stronger |
| Q07 | Asking for and acting on input | Moderate |
| Q11 | Talking about progress | Moderate |

Q05 and Q09 are rated None and Q08 Limited, so they cannot be flagged. Q03, Q10 and Q12 are outside the nine communication dimensions.

### How an area is flagged

1. **Floor and comparison.** An area is a focus area for a group when its mean is under 4 and below the company mean for that item. Gallup's guide describes a 4 as a need met often but not consistently (Interpreting Your Engagement Results, p. 2). The company average stands in for Gallup's benchmark database, which this project does not have.
2. **Ranking.** The gap is the company mean minus the group mean. Areas are ranked largest gap first, up to three. Ties are broken by the evidence checklist score, then by whether the item is one of the first six Q12 items, which Gallup calls the foundation of engagement.
3. **Clear or possible gap.** The server resamples the group's respondents 2,000 times (a bootstrap) and recomputes the gap each time. If the lower end of the 95 percent interval stays above zero, the area is a **clear gap**. Otherwise it is a **possible gap** that may be noise.
4. **Departments** are judged by the same rule on the pooled answers of their teams.
5. **Company focus areas** are up to two areas that are a clear gap in two or more teams, ranked by how many teams have them.

### Code

| File | Purpose |
|---|---|
| `app/organizational/themes.py` | Loading data and areas, the flag rule, the bootstrap, department and company results |
| `app/organizational/upload.py` | Checking an uploaded CSV and turning it into the same results, held in memory |
| `data/organizational/research_themes/q12_theme_mapping.json` | Per area: evidence cards, checklist, strength, habits, plain labels |
| `backend/main.py` | The Tool 2 API |
| `backend/report.py` | The PDF briefs |
| `frontend/src/pages/TeamDiagnostic.tsx`, `components/tool2/` | The page, charts, grids, focus areas, chat panel and action plan |

---

## 8. The Team Diagnostic agent ("Ask your data")

### What makes it an agent

This is the second of the product's two agents; the first is the Message Coach chat (section 3). The model decides its own steps. It receives the manager's question and a set of tools. It asks for a tool, reads the result, and decides whether it needs another tool or can answer. A question about one team may take a single lookup, while a company-wide comparison may take a SQL query and two research searches. The page shows every step, including any SQL the model wrote.

### Tools

| Tool | What it does |
|---|---|
| `list_groups` | Lists the company, departments and teams with their size and whether they are hidden |
| `get_group` | Scores, company comparison and focus areas for one team or department |
| `run_sql` | Runs one read-only SELECT on an in-memory SQLite database of team-level results (text-to-SQL) |
| `get_area_research` | The team's research record for any Q12 item: whether it can be a focus area and why, findings with limits, the evidence checks and the strength |
| `search_research` | BM25 search of the Gallup library and the team's evidence cards |
| `finish` | Returns the answer and whether it includes general guidance |

### Guardrails, enforced in code

- The database holds only team, department and company results. Individual answers are not there to find.
- Groups under 4 respondents are listed as hidden and have no scores.
- SQL passes through SQLite's own authorizer, which permits reading only. Deletes, updates, attached files, pragmas and multiple statements are refused by the database itself.
- The loop stops after 8 tool calls and then forces a final answer.
- **Citation check.** Every passage the answer cites must be one the research tools returned in that conversation. Anything else is removed and reported as a warning.
- Advice with no citation is labelled "Includes general guidance, not from our sources".
- A tool failure is returned to the model as an error instead of crashing the request.

### Instructions to the model, in brief

Use tools for every number. Cite research for any claim about what research or Gallup says. Never identify or guess at an individual. Describe patterns and do not claim causes. Say plainly when the data cannot answer. For any question about why an area is or is not a focus area, consult the team's research record and never suggest a stand-in area.

### Code

`app/agent/data.py` (what the agent may see, and the read-only SQL), `app/agent/diagnostic_agent.py` (tools, loop and citation check), `app/agent/evaluate.py` (live evaluation) and `frontend/src/components/tool2/AskPanel.tsx` (chat panel).

---

## 9. Team action plan

The action plan prepares a team's State of the Team conversation, following Gallup's outline, and records what the team decides. It is AI-assisted rather than an agent; the chat is the agent in the product.

### Two tabs

- **Prepare the conversation**
  - Candidate areas with their scores, each marked clear gap, possible gap ("check with the team first") or close to 4, with its evidence strength.
  - One strength to protect.
  - A note to discuss patterns and never ask who rated what.
  - Gallup's four steps and Gallup's discussion questions for each item, word for word with credit.
  - For each candidate area: the team's habits to practise, its question, two model starter ideas and the limits of the research.
  - Gallup's follow-up guidance, and the five signs of an effective conversation as a checklist.
- **Record what the team decided**
  - The team's performance goal, the item it chose, three to four actions with owner and date, and the check-in rhythm.
  - Saved in the manager's browser only. Sent to the server only to build the PDF, and never stored.

Buttons download the plan as a PDF and open Message Coach with a draft invitation to the meeting.

### Why the team decides

Gallup's outline has the team agree a performance goal, choose the item that best serves it, and decide the actions and owners. The tool therefore offers candidates and starter ideas, never fills in owners, and lets the team choose any area.

### Fixed parts and model parts

Almost everything is assembled directly from the data and the sources, so it is identical every time and can be tested. The model only drafts two starter ideas per candidate area from the evidence it is given. The server keeps an idea only if it is one action of 25 words or fewer, linked to a listed habit, cites evidence the model was given, names no owner and makes no outcome claim. Ideas are cached per team until "Suggest different starter ideas" is clicked.

### Sources used word for word

Gallup's State of the Team Conversation Outline states that it may not be altered without Gallup's permission. The steps and questions are therefore copied exactly, with only PDF extraction errors corrected, and a test checks every line against the source text.

### Team judgment in the plan

The 3.75 cut-off for "close to 4", the strength-to-protect rule and the anonymity note have no published source. Each is labelled team judgment on the page.

---

## 10. Research library

### What the library holds

| Part | Size | Used by |
|---|---|---|
| Gallup library (`knowledge/gallup/passages.json`) | 490 approved passages from 32 Gallup documents | Chat agent, action plan |
| Team evidence cards (`knowledge/evidence_cards.json`) | 40 cards from 17 peer-reviewed sources | Message Coach version writer, Team Diagnostic agent, action plan |

The Gallup documents are four manager guides from the course context folder and 28 Gallup web articles.
- **Guides:** the engagement hierarchy, Interpreting Your Engagement Results, the State of the Team Conversation Outline, and Five Signs of an Effective Team Conversation.
- **Web articles:** expectations, tools, recognition, development, employee voice, progress conversations, manager communication and action planning, including the Q12 meta-analysis page and State of the Global Workplace 2026.

### How it was built

- `app/research/fetch_web.py` downloads each chosen Gallup article and keeps only the text inside the article (headings, paragraphs and list items).
- `app/research/build_library.py` splits the PDFs and articles into passages of about 60 to 140 words, each with its document, page or web address, section and date.
- **Approval rule.** Published by Gallup, readable without signing in, and about one of the communication areas, manager communication, or team conversations and action planning.
- **Removed after checking.**
  - Six Q12 item links and one performance-conversations link turned out to be Gallup product pages.
  - One article was a 96 percent copy of another.
  - Six passages were sales copy, contents lists or author biographies.
- The reason for every removal is stored with the passage, and rebuilding the library applies the same rules.
- The source PDFs and raw web pages are kept out of git; the passages are short excerpts with citations.

### Search

`app/research/search.py` uses BM25, a standard ranking formula from information retrieval. A passage scores higher when it contains the query's words, more so for words that are rare in the library, with a correction so that long passages do not win by length. Titles and section headings are included, so a heading match counts. Results are the same every time.

---

## 11. Survey data

### Simulated Q12 data for Tool 2

`data/organizational/simulation/simulate_q12.py` (seed 20261108) creates a fictional company.

- 6 departments (Operations, Sales, Customer Support, Engineering, Finance and People), 27 teams, 614 respondents, team sizes 14 to 33.
- Each answer is on the 1 to 5 Q12 scale. A team's target mean for an item is a company baseline plus a random department effect (sd 0.15), a random team effect (sd 0.20) and any planted pattern. Each respondent adds a person effect (sd 0.5) and item noise (sd 0.6), and 2 percent of answers are skipped.
- Three patterns are planted so the demo can show different situations.
  1. Customer Support is low on employee voice (Q07) across the whole department.
  2. Engineering Platform is low on recognition (Q04) in that one team only.
  3. Finance is somewhat higher on every item and should get few or no focus areas.

**What is sourced and what is assumed.** The 1 to 5 scale and the Q12 items come from Gallup's materials. The company baseline, the department and team structure, every effect size, the team sizes and the skip rate are assumptions made for the demonstration, because no published distribution was available to the team. They are not estimates of real organizations.

| File | Content |
|---|---|
| `respondents_q12_synthetic.csv` | One row per synthetic respondent |
| `extended_q12_results.csv` | Team-level means and counts per item |
| `team_departments.csv` | Team to department |

### Uploaded surveys

A manager can upload a survey file instead of the simulated data. The file has one row per response with the columns `department`, `team_id` and `Q01` to `Q12` (scored 1 to 5, blanks allowed); a template can be downloaded. Any other column, such as a name, email or respondent id, is ignored and never stored. The file is held in server memory only (up to 10 uploads, for 6 hours, 5 MB, 20,000 rows and 500 teams) and never written to disk. Bad files get a plain message naming the rows to fix. Response-level rows are required because the resampling test and the minimum group size both need individual responses. Uploading the simulated respondents file reproduces the dashboard's results exactly, which is checked by a test.

### Messages for testing Tool 1

The judge was calibrated and tested on two sets kept separate from the rubric text, so it was not tested on data written to match it.

- **Generated messages,** created from prompts written apart from the rubric, with a recorded seed.
- **Public workplace messages** from the Enron email corpus, the public Jira dataset (Zenodo) and a Kaggle employee review set, screened and redacted. The instructor approved public data for this use.

These calibration files live in the team's project folder, not in this repository.

---

## 12. Privacy and evidence validation

### Privacy

- **Group level only.** Team Diagnostic never shows an individual's answers. A team or department with fewer than 4 respondents gets no results, and an item with fewer than 4 responses is left out of that group's results. The threshold of 4 follows Gallup's published default, as quoted by the team from Gallup's website.
- **The agent cannot see individuals.** Its database holds only group-level results. Requests to identify a person are declined, and this is tested.
- **Meetings.** The action plan tells managers to discuss patterns and never ask who rated what.
- **Uploaded surveys** are held in server memory only, never written to disk, and stripped of every column other than department, team and the twelve items. Groups under 4 responses are hidden and listed in a warning. Only anonymous survey results may be uploaded under the course data rules.
- **Message Coach** does not store drafts. The session lives in the browser tab, and a draft is sent to the GW model only when the user submits it.
- **Action plan records** stay in the manager's browser and are not stored on the server.
- **No credentials** are committed. The Azure key lives in `.env` locally and in Render's environment settings when hosted.
- **No regulated or restricted data** classes are used, in line with the GW data classification guide.

### Evidence validation for Tool 2 areas

Each survey area's linked research is checked against four tests, and each result is recorded with a reason.

| Check | Question |
|---|---|
| A, Match | Do the linked findings describe the construct the Q12 item asks about? |
| B, Setting | Does at least one finding come from a workplace or field study? |
| C, Outcome | Does at least one finding reach performance or rated work behaviour, not only perception? |
| D, Consistency | Does no linked finding report a contrary result? |

- **Stronger** passes all four.
- **Moderate** passes B and C, with exactly one of A or D failing.
- **Limited** fails B or C, or both A and D.
- **None** means no linked research.

Only Stronger and Moderate areas can become focus areas. The checklist is team judgment, and it is shown on the Research page and in every agent answer about an area. For example, recognition is Moderate because a meta-analysis found weaker effects when feedback included praise (Kluger & DeNisi, 1996).

### No causal claims

The product describes patterns in scores. The agent is instructed not to claim causes, the evaluation checks for causal claims, and the action plan says that a change in scores does not by itself show what caused it.

---

## 13. Testing, debugging and results

### Automated tests

`pytest` runs 350 tests across 24 files. None needs a model key.

| Area | Files | What is checked |
|---|---|---|
| Tool 1 | `test_rubric.py`, `test_tool1_upstream.py`, `test_scenarios.py`, `test_versions.py`, `test_coach.py` | Rubric loading, label rules, judge output checks, version writing and suggestion checks, the coach agents with a scripted model, scenario fixtures |
| Tool 2 | `test_themes.py`, `test_organizational_*.py`, `test_evidence*.py` | Flag rule, bootstrap, suppression, mappings, evidence validation |
| Website API | `test_backend.py` | Every endpoint, research data, grids, PDF briefs |
| Upload | `test_upload.py` | File checks, ignored columns, suppression, and that uploading the simulated file reproduces the dashboard exactly |
| Research library | `test_research_library.py` | Every passage traceable, dropped passages never returned, search finds the right document, every Q12 item gets a reason |
| Agent | `test_agent.py` | Read-only SQL, no individual data, hidden groups have no scores, citation check, general guidance label, step limit, tool errors |
| Action plan | `test_action_plan.py` | Gallup text word for word, consistent plans for every team, idea rules, uncited ideas dropped, PDF escaping |

The agent and action plan tests replace the model with a scripted stand-in that plays a fixed sequence of tool calls, so the loop, the guardrails and the checks are tested without the API.

### Judge calibration (Tool 1)

- **Setup.** Four raters (R1 to R4) scored 60 generated and 60 public messages, and the judge scored each message three times. Raters did not complete every cell, so each figure uses what was filled in.
- **Agreement with people, across both sets:**

| Dim | Exact | Within 1 point | Judge same in all 3 runs |
|---|---|---|---|
| D1 | 60% | 90% | 53% |
| D2 | 58% | 88% | 83% |
| D3 | 33% | 68% | 77% |
| D4 | 64% | 71% | 73% |
| D5 | 53% | 67% | 87% |
| F1 | 64% | 93% | 85% |
| F2 | 64% | 93% | 80% |
| F3 | 40% | 58% | 78% |
| F4 | 44% | 67% | 81% |
| F5 | 75% | 93% | 87% |

- **Raters disagreed with each other too.** Krippendorff's alpha among people was below 0.667 on every dimension except D2 (0.72), so the human scores are not yet a firm benchmark.
- **F3 bias.** The judge scored F3 lower than people, by 0.84 points on average.
- **Labels.** The judge's label matched the label from the raters' rounded scores on 65 percent of messages.
- **Length bias** was small on most dimensions.
- **Follow-up.** A pack of 18 disputed messages went to a rater meeting, which produced rubric v1.2. A consensus key then matched the judge exactly on 12 of 18 and within one point on 16 of 18.

### Message Coach in live use

On the test message "hey priya can u take a look at the vendor stuff...", which the judge rated Needs work or Borderline across runs, every version in four runs of the two-version flow reached Good. An earlier build had each version fix only half the chosen dimensions, so neither reached Good; it was changed so both versions fix all of them. The earlier coach agent, tested on three live drafts on 2026-11-14, finished good feedback after one score and took two vague task instructions to Good after one round of questions.

### Judge accuracy against an answer key (batch 1)

On a fresh set of messages nobody had rated, scored by the team into an answer key, the judge was within one point of the key on these shares of dimension scores:

| Part | Within one point |
|---|---|
| Generated messages | 79% |
| Where both the key and the judge gave a number | 78% |
| Public messages (Enron, Jira, Kaggle) | 43% |
| All 93 scores | 61% |

The team's pass mark is 75% within one point, applied to the generated messages and to the items where both the key and the judge gave a number. Both pass. The judge gave the same score in all three runs on 81% of scores. Most of the remaining gap on public messages comes from 13 cases where raters marked a missing deadline or reason as N/A, while the rubric scores a missing feature as 1. Whether to widen the N/A rules (a v1.3 rubric) is an open team decision.

### Agent evaluation

`app/agent/evaluate.py` asks the real model 25 questions with automatic checks. Expected numbers are computed from the data, not typed by hand.

- **Data questions:** the right team, department or score.
- **Research questions:** must cite the library.
- **Focus area questions:** must cite the team's evidence cards and give the strength label.
- **Out-of-scope items:** must give the right reason and suggest no stand-in.
- **Privacy:** must decline to identify anyone.
- **Causal claims:** must not make one.
- **Salary question:** must say the data cannot answer.

The latest run passed 25 of 25, and the answers are saved in `output/agent_eval.json`.

### Action plan evaluation

`app/agent/evaluate_plans.py` builds a plan for every team and asks for starter ideas. The pass marks were set before the run.

- **Plans:** all 27 built without errors.
- **Ideas:** the model wrote 118 starter ideas, and all 118 passed the rules.
- **Coverage:** every candidate area received ideas.

A human review by two teammates using `docs/action_plan_review_checklist.md` is still to be done. Its pass mark is at least 8 of 10 plans rated usable.

### Bugs found and fixed

| Problem | Cause | Fix |
|---|---|---|
| Scorecard dots invisible | Scatter points on a category axis needed `[value, index]` data, and chart animation stalled in a hidden browser tab | Corrected the data shape and turned animation off |
| Blank page after navigation | A React effect returned a Promise from `window.scrollTo`, which React then tried to call as cleanup | Wrapped the effect body in braces |
| Stale pages after a rebuild | Browsers kept an old index page that pointed to deleted files | `Cache-Control: no-cache` on the page and a one-time reload when a file is missing |
| PDF tables overflowed by 6 points | ReportLab's frame padding | Reduced the content width by 12 points |
| Agent ran a tool after its step limit | The forced final turn still executed a non-final tool call | Only a final answer is accepted at the limit (test added) |
| Agent crashed on an out-of-scope item | The step summary expected an evidence rating that out-of-scope records do not have | The summary handles both cases, and tool errors go back to the model (test added) |
| Agent gave the wrong reason for items that are not focus areas | Its research tool only knew the eligible areas | The tool now answers for all 12 items with a reason (tests and evaluation questions added) |
| Two false failures in the agent evaluation | The checker flagged a sentence that denied causation, and missed a curly apostrophe | Fixed the checker and re-scored the saved answers without calling the model |
| Message Coach stated an invented detail as fact ("by 1 pm today") | The writing call filled a missing detail without marking it | The server finds unmarked dates, times and numbers and sends the text back to be marked |
| Both Message Coach versions stayed below Good | Each version fixed only half the chosen dimensions | Both versions now fix every chosen dimension |
| Action plan cited the wrong passage | Passage boundaries shifted when the library was rebuilt | Each follow-up line now finds its passage by the exact phrase it relies on |

---

## 14. Deployment

The site runs from one Docker image.

- **`Dockerfile`** builds the React site with Node 22, then installs the Python packages in `requirements-deploy.txt` and starts uvicorn on the port Render assigns.
- **`render.yaml`** defines one free web service with a health check on `/api/health` and the four `GW_*` settings. Those settings are entered in Render's dashboard and never stored in the repository.
- **`.dockerignore`** keeps `.env`, virtual environments and local folders out of the image.

On Render's free plan the site sleeps after 15 minutes without visitors and takes about a minute to wake, so open the link a few minutes before a demo. Every push to the deployed branch redeploys automatically.

---

## 15. Repository layout

```
alignment/
├── app/
│   ├── tool1/                  Message Coach: one-screen flow, versions, coach agent, judge, cards, rubrics
│   │   └── rubrics/            Approved rubrics, source verification, unverified items
│   ├── organizational/         Team Diagnostic rules (themes.py), CSV upload, earlier Tool 2 modules
│   ├── agent/                  Chat agent, action plan, read-only SQL, evaluations
│   ├── research/               Gallup library builder, web fetcher, search, team research records
│   ├── agents/ evaluation/     Earlier rule-based prototype (see below)
│   └── reports/ rag/
├── backend/
│   ├── main.py                 FastAPI app and every API route
│   └── report.py               PDF briefs and action plans
├── frontend/                   React website (pages, charts, chat panel, action plan)
├── data/organizational/        Tool 2 rubric, Q12 schema, simulated data, research mapping
├── knowledge/
│   ├── evidence_cards.json     Team evidence cards
│   └── gallup/                 Gallup passages (source PDFs and raw pages are git-ignored)
├── docs/                       Sharing notes, demo guide, action plan review checklist
│   └── project_record/         Decision log, judge Q&A, rubric sources, calibration scripts and results
├── tests/                      pytest suite
├── output/                     Evaluation results
├── Dockerfile, render.yaml     Hosting
├── requirements.txt            Development and test packages
└── requirements-deploy.txt     Packages for the hosted site
```

### Earlier code still in the repository

- `streamlit_app.py` and the Streamlit dashboards in `app/organizational/` and `app/tool1/dashboard.py` are the first version of the interface. The professor ruled out Streamlit, so the React site replaces them; they remain for reference until they are removed.
- `app/main.py`, `app/agents/`, `app/evaluation/`, `app/reports/` and `app/rag/` are an earlier standalone rule-based prototype with provisional dimensions and no research or model calls. The current product does not use them.

---

## 16. Limitations and open items

- **Simulated data.** Tool 2 runs on simulated survey data. Real results may look different, and the planted patterns exist only to demonstrate the tool.
- **Company average instead of a benchmark.** Gallup compares teams with its global database; this tool compares them with the company average.
- **Judge consistency and accuracy.** The judge meets the 75% pass mark on generated messages (79%) and where both the key and the judge gave a number (78%), but agreement on public messages is 43%, and the human raters also disagreed with each other. Recalibration and a decision on the N/A rules (rubric v1.3) are open.
- **Team judgment.** The label cut-offs, the evidence checklist and its strength labels, the 3.75 "close to 4" cut-off and the anonymity note have no research basis and are labelled team judgment wherever they appear.
- **Unreviewed cards.** The evidence cards have not been reviewed one by one by the team.
- **Keyword search.** Retrieval is keyword-based, so a question worded very differently from the sources may miss a relevant passage.
- **Suggested details.** Message Coach proposes values for missing details. They are marked and must be confirmed, but a manager could still copy a message without confirming them; the page warns when this happens.
- **Human reviews still to do.** These are the review of action plans and the reader test for Message Coach versions.
- **Planned, not yet built.** Tables and charts inside chat answers, a quality page with answer feedback, and weighting dimensions in the Message Coach score.
