# Likely judge questions and plain answers

Each entry gives a question judges may ask, a plain answer, and where the answer comes from. Entries are added as each piece is decided or built.

## Tool 1 rubric

**Q. Where do your rubric dimensions come from? Did the AI make them up?**
A. Every dimension definition traces to a named published study, with the page cited in `docs/rubric/sources_verification.md`. What turns a research construct into something a judge can see in a message (the five-level descriptors, the cutoffs, the label rule) is our team's judgment, and the rubric labels it that way. (DECISIONS.md C1, D1)

**Q. Is this research about workplaces or about classrooms and labs?**
A. We prefer workplace evidence. A pooled study counts only if it includes workplace or field studies, and we label it "Mixed" on every slide. Classroom-only, lab-only, and health-only reviews are excluded, which is why Hattie and Timperley (2007), Shute (2008), Harkin et al. (2016), and Latham, Erez, and Locke (1988) were dropped. (DECISIONS.md D1)

**Q. Your feedback dimensions lean on Kluger and DeNisi (1996). Isn't that mostly lab research?**
A. Yes. Roughly 7% of its effects come from field studies, and it reports no separate workplace result for the features we use. We keep it because it is the largest feedback meta-analysis. No workplace study we found tests task focus versus self focus (F1) or discouraging wording (F5). Su and Jiang (2023) is a workplace study for F1, but it covers positive supervisor feedback only. We say so on the slide and add workplace studies where they exist, which are Moon (2019) for specificity, Su and Jiang (2023) for positive feedback, and Li et al. (2026) for next steps. (`docs/rubric/table_with_sources.md`)

**Q. Does giving a reason for a task (D3) improve performance?**
A. Not that we can show. Kleingeld et al. (2011) found goals given with a rationale did no better than goals given without one, and Dirkmaat et al. (2023) found a stated benefit did not change behavior. We keep D3 because explanations are linked to trust in the manager and to how the manager is judged (Colquitt et al., 2001). We claim nothing more. (DECISIONS.md C1 row 4; rubric_task_instruction.md v1.2)

**Q. Isn't D3 (why) just a repeat of D1 (what counts as done)?**
A. They score different clauses. D3 scores only the purpose clause, such as "this feeds Monday's audit." A completion condition in the same sentence, such as "the totals have to tie to the ledger," is scored under D1, and the judge may not quote the same words for both. (rubric_task_instruction.md v1.2)

**Q. Why aren't effect sizes in the rubric?**
A. The rubric is the instruction sheet the LLM judge reads, so it says what to look for in a message. The numbers that show why those features matter live in a separate evidence table for the presentation. (DECISIONS.md C1 row 2)

**Q. How do you know a better-scored message is actually better for the reader?**
A. That is what our evaluation tests. Link 1 checks that the rewrite actually adds the rubric features, rated blind by people. Link 2 checks that readers understand rewritten messages better. Links 3 and 4 rest on the published research and the Q12 mapping, and the Q12 mapping is labeled team judgment. (DECISIONS.md C1 row 5)

**Q. Why does every dimension have five described levels? Did the research give you those?**
A. No. The research tells us which features matter, but no source gives a scale for scoring a message. We wrote a description and one example message for each of the five levels so the LLM judge and human raters have the same reference points, and each example differs from the next by one feature. The level wording is our team's design, and we label it that way. (DECISIONS.md E1)

**Q. How do you know raters and the LLM judge agree on the levels?**
A. We don't know yet. The pilot will have people label a sample by hand and compare their scores with the judge's, level by level, and repeat the judge's runs to check consistency. Until then the five-level wording is untested. The judge also has to quote its evidence before giving a score, so a reviewer can see why each score was given. (DECISIONS.md E1; not_verified.md section 10)

## Tool 1 pipeline

**Q. Doesn't the same AI grade its own rewrite?**
A. No. The judge and the rewriter are separate calls. The judge scores the draft against the rubric, the rewriter works from those scores, and the judge then scores the rewrite with the same rubric as if it were a new message. The user sees both sets of scores. We still test the rewrites with people in Link 1, because a judge score alone is not proof that a message is better. (DECISIONS.md F1 row 1)

**Q. How does the tool know whether a message is a task instruction or feedback?**
A. The user picks the type. The judge then checks whether the draft fits that rubric, and if it does not, it declines to score and says why, so the user can switch. We may later let a model detect the type automatically, which we would test for accuracy first. (DECISIONS.md F1 row 2)

**Q. What stops the rewriter from making up a deadline or a reason?**
A. The rewriter may not add facts the writer did not give. Where something is missing, such as a due date, it inserts a marked placeholder like "[due date?]" for the writer to fill in. The rewrite shows where the missing piece belongs, and the writer stays responsible for its content. (DECISIONS.md F1 row 3)

**Q. Why does the rewrite show "pending" in place of a score?**
A. When the draft is missing something only the writer knows, such as a due date, the rewrite leaves a placeholder like "[due date?]". We do not score text that does not exist yet, so that dimension shows as pending and the overall label waits. Once the writer fills it in, the same judge scores the message again. This rule is our team's design. (DECISIONS.md F1 row 3a; rubric v1.1)

**Q. Where is the RAG in Tool 1, and where do its explanations come from?**
A. Before rewriting, the rewriter searches a small store of evidence cards and pulls the ones for the dimensions that scored low. Each card holds a rubric definition, a paraphrase of a published finding, and the source and page it came from. The rewrite comes with a short note on why each change was made, citing the card's source. The cards are written by our team from sources we read, so the tool cannot cite a paper we have not checked. (DECISIONS.md F1 row 4)

**Q. Which AI model does Tool 1 use, and why only one?**
A. GPT-5.4 at medium, through the API key GW provides. Course rules require GW-provided APIs, and GW offers this one model, so it runs both the judge and the rewriter. Because the same model scores its own rewrite, we check the judge against human raters and across repeated runs rather than trusting its scores alone. (DECISIONS.md F1 row 5)

**Q. What is the app built with, and where does it run?**
A. Streamlit, a Python library that turns a Python program into a web page. The demo runs on a team laptop and calls the GW-provided model over the internet. We chose Streamlit because the team works in Python and it supports the charts, tables, and downloads we show in the demo. (DECISIONS.md F1 row 6)

**Q. Do you store what people write?**
A. No. The app keeps a user's drafts and scores only while the page is open, so they can compare versions, and clears them when the page closes. Each draft is sent to the GW-provided model to be scored and rewritten, and nothing is saved on our side. The screen tells users not to paste regulated or restricted data. We may add saved history later, which would need a retention rule and instructor sign-off. (DECISIONS.md F1 row 7)

**Q. How did you test Tool 1, and on what messages?**
A. On two sets. One is generated by the model from prompts that never show it the rubric, with every prompt and seed recorded and samples read by people outside the team for realism. The other is real workplace text from a public source, used with the instructor's approval and with personal details removed. We report the two sets separately, because the same model that wrote the first set also does the judging. On both we compare the judge with human raters, rerun it to check consistency, check for bias toward length or style, and test whether rewrites add the rubric features (blind check) and whether readers understand them better. (DECISIONS.md F1 row 8)

**Q. When does a dimension get N/A, and can the tool hide weak spots that way?**
A. N/A means the dimension does not apply to that message, for example a deadline for a standing rule such as "from now on, cc me on vendor emails". If the feature applies but is missing, the message scores 1, so N/A cannot be used to avoid a low score. Each dimension has a written N/A rule that our team agreed in a rater calibration meeting. If fewer than three dimensions apply, the judge declines to score the message. (DECISIONS.md F1 row 21; rubric v1.2)

**Q. How did you calibrate the judge?**
A. Four of us scored 120 messages, half written by the model from prompts that never showed it the rubric, half real workplace messages from public sources. The judge scored each message three times. We found that we disagreed with each other more than the judge disagreed with us, so we met, agreed on how to read the levels, and wrote those readings into the rubric (v1.2). On the messages we discussed, the updated judge matched our agreed score exactly on 12 of 18 and was within one point on 16 of 18. An independent re-score is next, to show whether people now agree with each other. (calibration/results/calibration_report.md; DECISIONS.md F1 rows 20 and 21)

**Q. Why can Tool 2 flag employee voice (Q07) but not team norms (Q09)?**
A. An area becomes a theme only if our research supports it and links to it directly. For Q07, two field studies show that people speak up more when managers listen, consider ideas fairly and act on them (Detert & Burris 2007, a restaurant chain; Edmondson 1999, 51 teams in a manufacturer). We rate this Moderate, not Stronger, because earlier surveys found no such link and a review calls the evidence on team outcomes limited (Morrison 2014). For Q09, research shows that sharing information well goes with better team performance, but Q09 asks whether coworkers are committed to quality, so the link is indirect and Q09 stays out. The Q07 habits (ask for input, say what you will do with it, report back) are shown in Tool 2 only. (DECISIONS.md F1 row 24)

**Q. How are Tool 1 and Tool 2 connected?**
A. They share one store of research cards, so both tools rest on the same sources. Otherwise they work independently. Tool 2 tells a manager which communication areas a team should work on, with the research, habits to practice and a question for the team. It does not send anyone to Tool 1 or name Tool 1's scoring dimensions. We kept them apart on purpose, so each tool can be explained and judged on its own. (DECISIONS.md F1 row 25)

**Q. How do you decide whether research for an area is Stronger, Moderate or Limited?**
A. With four written checks. Does the research describe what the survey item asks about? Is at least one study from a real workplace? Does it reach job performance or rated work behavior, not only how people feel? Does any linked study point the other way? Passing all four is Stronger. Real workplace evidence with a performance or behavior outcome, but a partial match or a contrary study, is Moderate. Anything weaker is Limited and never becomes a theme. The number of checks passed only decides the order when two areas are exactly equally far below the team average. Each check is recorded with its reason, so anyone can audit the label. Weighting the four checks equally is our team's judgment. (DECISIONS.md F1 row 26)

**Q. How does Tool 2 decide which areas a team should work on?**
A. An area is flagged when the team scores under 4 on it and also below the company's average for that item. Gallup finds a team's opportunities by comparing its items with Gallup's global database; we do not have that database, so the company average stands in for it. Gallup describes a 4 as a need met often but not consistently, which is why we use 4 as the cutoff, though the exact value is our judgment. Flagged areas are ordered by how far below the company the team sits, and at most three are shown. A team that scores well everywhere gets no themes. Only areas our research supports can be flagged at all. (DECISIONS.md F1 rows 26 and 27)

**Q. Where does Tool 2's data come from, and is it realistic?**
A. It is simulated, because Gallup may not provide data. We built a fictional company of 6 departments and 27 teams, 614 respondents in all, answering the twelve Q12 items on Gallup's 1 to 5 scale. Each answer combines a company baseline, a department effect, a team effect, a person effect and noise, so a person's answers move together and teams in one department resemble each other. Team sizes and effect sizes are our assumptions, documented in the code with the random seed; we did not find published distributions to copy. Three patterns were planted on purpose so the demo can show the difference between a department-wide gap and a single-team gap; everything else is random. (DECISIONS.md F1 row 28)

**Q. How does Tool 2 protect anonymity?**
A. It only reports averages for groups, never individuals, and it follows Gallup's default suppression rule. A team or department with fewer than four respondents gets no results, and any survey item with fewer than four responses is left out of that group's results. Small groups matter because a manager who knows who is on a two-person team could work out an individual's answer from the average, and people who think their answers can be traced answer less honestly. (DECISIONS.md F1 row 29)

**Q. How is the website built?**
A. In two parts. The backend is FastAPI, a Python web framework. It wraps our existing Python code for both tools and answers requests such as "themes for this team" or "review this draft" with data. The frontend is a React app written in TypeScript. It draws the pages, charts and navigation in the browser and asks the backend for data. For the demo the React app is compiled into plain files that FastAPI serves, so one Python process runs the whole site. All analysis stays in Python; the frontend only displays results. (DECISIONS.md G2 rows 2 and 3)

**Q. Why replace Streamlit?**
A. Our professor ruled it out and asked for an interface that looks like professional software. Streamlit is quick for prototypes but limits layout and design. React gives full control, and the Python analysis did not change. (DECISIONS.md G2 row 2)

**Q. Why does the revised message have blanks in brackets, and what does the manager do with them?**
A. The coach is never allowed to invent facts such as a deadline, a format or which file is meant, so anything only the writer knows becomes a bracketed question like "[which materials?]". When it fixes outcome specificity, it checks six parts named in our own rubric (the thing worked on, the output, format, scope, quantity, and what counts as done). Below the revision each blank becomes a labelled field. The manager types the details, the message fills itself in as they type, and the finished message is scored again by the same scorer, so they see the final label before sending. Until the blanks are filled the revision is marked "Pending your details", not Good. (DECISIONS.md F1 rows 3a and 26)

**Q. What is in the downloadable brief, and how is it made?**
A. A manager on Team Diagnostic clicks "Download brief (PDF)" and gets a branded PDF for the team, department or company they are viewing. It holds the headline numbers, the scorecard chart, the focus areas with habits to practice and questions to ask, the research behind each one, and for a department or the company a colour grid of groups by area. The server builds it on request with ReportLab, a Python PDF library, from the same results the website shows, so the brief and the screen always agree. It is meant to be brought to the team conversation. (DECISIONS.md G2 row 7)

**Q. What do the colours mean?**
A. In the results, red marks a clear gap, gold a possible gap, and green a result at or above the company average. Everything else in the results is navy, so a colour on a chart or a focus area always carries meaning. An earlier version numbered the focus areas in green, and a judge pointed out that this clashed with green meaning good, so we changed it. Green still appears as a brand accent on labels that are not results, such as section headings and page underlines. (DECISIONS.md G2 rows 11 to 13)

**Q. Can someone with colour blindness read the results?**
A. Yes. Every coloured result also carries a word, such as Clear gap, Possible gap, Good or Needs work, so colour is never the only signal. A Colour-blind friendly switch in the header also swaps red and green, the pair most people with colour vision deficiency find hard to tell apart, for vermillion and blue from the Okabe and Ito colour-blind-safe palette. One switch changes every page at once, and the browser remembers the choice. (DECISIONS.md G2 row 16)


## Research library (DECISIONS.md H1)

**Q. Where does the tool's research come from?**
A. From a library of 454 short passages taken from 28 Gallup documents: four Gallup manager guides on Q12 results and team conversations, and 24 Gallup articles on expectations, tools, recognition, development, employee voice, progress conversations and manager communication. Each passage keeps its document, page or web address, and date. The agents may only cite passages they retrieved from this library, and the server checks every citation.

**Q. How was the library chosen and checked?**
A. Sources had to be published by Gallup, readable without signing in, and about one of the communication areas the tool covers. Pages that turned out to be product pages were dropped, and so were passages that are sales copy or author biographies. The selection rule, the dropped items and the reason for each are recorded, and a script rebuilds the library the same way every time.

**Q. How does search work, and why not a vector database?**
A. It uses BM25 keyword ranking, a standard information retrieval method. It ranks passages by how many of the question's words they contain, giving more weight to rarer words. It needs no extra service and returns the same results every time, which makes it easy to test. The search function is separate from the agents, so it can be swapped for meaning-based (embedding) search later without changing anything else.


## Ask your data, the Team Diagnostic agent (DECISIONS.md H1 row 7)

**Q. In what sense is this an agent?**
A. The model decides its own steps. It is given five tools (list the groups, look up a team or department, run a SQL query on the results, search the research library, and finish) and a question. It picks a tool, reads the result, and decides whether it needs another tool or can answer. The same question about one team might take one lookup, while a company-wide comparison might take a SQL query and two research searches. The page shows every step it took, including the SQL it wrote.

**Q. What stops it from making things up?**
A. Four things, all in code rather than in the prompt. It can only state numbers that come back from its tools. Every research citation is checked against the passages the search tool actually returned in that conversation, and anything else is removed and flagged. Advice without a citation is labelled as general guidance. And it stops after eight tool calls, so it cannot loop.

**Q. Could it reveal how an individual answered, or run harmful SQL?**
A. No. Its database only holds team, department and company results, so individual answers are not there to find. Groups under four people are listed as hidden with no scores. SQL runs through SQLite's own authorizer, which allows reading only, so a delete, an update or attaching a file is refused by the database itself. In our tests it declined requests such as "who on Dispatch gave the lowest score".

**Q. How did you test it?**
A. Two ways. Automated tests run without the model, using a scripted stand-in, and check the read-only SQL, that hidden groups have no scores, that unverified citations are removed, that uncited advice is labelled, and the step limit. A live evaluation of 20 questions runs against the real model, covering data questions whose correct answers are computed from the data, research questions that must cite the library, privacy refusals, causal claims, and an out-of-scope question. On the first run (2026-11-13) 18 of 20 passed. Both failures were errors in our automatic checker rather than in the answers: one flagged a sentence that denied causation, and one missed a curly apostrophe in "can't". After fixing the checker and re-scoring the same saved answers, 20 of 20 passed. After adding the team's own research (row 8) the set grew to 24 questions, including four on the evidence behind focus areas, which must cite the peer-reviewed cards and state the strength label. A fresh run on 2026-11-13 passed 24 of 24. Two questions were then added on items that cannot be focus areas (row 9). The first run of that version crashed on one of them, a bug in the step summary that was fixed with a test added. The next full run passed 25 of 25, with both new answers giving the reason from the team's rubric and mapping and suggesting no stand-in area. The answers and the checker are in output/agent_eval.json and app/agent/evaluate.py.


**Q. Can a manager ask why an area was flagged and how good the evidence is?**
A. Yes. The assistant has a tool that returns the team's research record for any survey area: the peer-reviewed findings behind it with their setting, limits and page, the four evidence checks, and the resulting strength label. Asked about recognition, for example, it reports that the evidence is moderate, cites the workplace study that supports it (Su & Jiang, 2023), and explains that it is not rated stronger because a meta-analysis found weaker effects when feedback included praise (Kluger & DeNisi, 1996). Both the strength labels and the selection of findings are our team's judgment, and the record says so. (DECISIONS.md H1 row 8)


## Team action plan (DECISIONS.md H1 row 10)

**Q. How is the action plan built, and is it an agent?**
A. It is AI-assisted, not an agent. Almost all of it is assembled directly from the data and the sources, so it is the same every time: the team's candidate areas and scores, its habits and question from our research, Gallup's four State of the Team steps and item questions word for word, Gallup's follow-up guidance and the five signs of an effective conversation. The model only drafts two starter ideas per area, from the research it is given. The chat assistant is the agent in the product.

**Q. Why doesn't the tool just tell the team what to do?**
A. Because Gallup's own process says the team should choose. Gallup's outline has the team agree a performance goal, pick the item that best serves it, and decide the actions and owners. So the tool prepares that conversation and offers options, and the Record tab captures what the team decided. Owners are never filled in by the tool.

**Q. How do you know the starter ideas are any good?**
A. Code checks every idea before it is shown: one action of 25 words or fewer, linked to a listed habit, citing evidence the model was actually given, naming no owner and promising no outcome. In a live run across all 27 teams on 2026-11-13, all 118 ideas passed these checks and every candidate area received ideas. What code cannot check, such as whether an idea respects a research limit, is covered by a human review: two teammates rate five plans each against a written checklist, with a pass mark of at least 8 of 10 plans usable, set before the review.

**Q. What about anonymity in the team meeting itself?**
A. The plan tells the manager to discuss patterns and never ask who rated what. That note is our own judgment and is labelled as such, because a team of four or five could otherwise guess who scored low. What the team records is kept in the manager's browser and is only sent to the server to build the PDF, never stored.


## Survey upload (DECISIONS.md H1 row 12)

**Q. Can a client use their own survey data?**
A. Yes. A manager or analyst uploads a CSV with one row per survey response: department, team and the Q12 item scores from 1 to 5. Every part of Team Diagnostic then runs on that file: the team, department and company views, the charts, the PDF briefs, the chat assistant and the action plan. A template is available to download.

**Q. What happens to the uploaded data?**
A. It is held in server memory for up to six hours and never written to disk. Only the department, team and item scores are read. Any other column, such as a name or email, is ignored and never stored, and the upload confirms which columns it ignored. Teams with fewer than four responses are hidden, as they are for the simulated data.

**Q. How do you know the upload gives correct results?**
A. Uploading our own simulated response file reproduces exactly the results the dashboard shows from the built-in data, which is an automated test. Files with problems, such as scores outside 1 to 5, a team listed under two departments, or missing columns, are rejected with a message naming the rows to fix.


## Message Coach agent (DECISIONS.md H1 row 13)

**Q. What makes Message Coach an agent now?**
A. After scoring the draft, the model decides what to do next instead of following a fixed sequence. It can rewrite the message, ask the writer for details only they know, score the current version, or finish. A message that is already good is scored once and returned. A vague instruction is rewritten, the writer is asked for the missing deadline or format, and the finished version is scored again. The page lists every step the coach took.

**Q. How do you stop it from making up details or changing what the writer said?**
A. The rewriter never invents facts. Where something only the writer knows is missing, it leaves a blank such as "[due date?]", and the coach asks about it. Answers go into the message word for word, and later rewrites are told to keep them. If a rewrite drops one anyway, the server discards that rewrite. The coach can only finish on a version the judge has scored, and it stops after three rewrites and two rounds of questions.

**Q. Why at most four blanks?**
A. Our clarity check looks for six parts of a clear request: what is worked on, the output, its format, its scope, the quantity, and what counts as done. On a one-line request that produced up to 14 blanks, which no manager would fill in. So a rewrite now leaves at most four, the details a reader most needs, and keeps the rest of the writer's wording. A message with only a few gaps is unaffected. The number four is our own judgment.


## Questions from the professor's judge call (2026-11-17), with detailed answers

These answers describe the product as built on 2026-11-17 (DECISIONS.md H1 rows 1 to 16, F1). Numbers come from files in the repository; where something is a plan or not yet done, the answer says so.

### The product

**Q. What exactly is your business idea?**
A. CommsAlign helps managers communicate more clearly with their teams. The main product is Message Coach: a manager pastes a task instruction or a piece of feedback before sending it, sees how it scores against a research-based rubric, gets two complete improved versions, refines the one they like in a short chat, and copies a final message. Team Diagnostic is the supporting context: it reads Q12 engagement survey results and shows which communication areas a team should work on, with the research behind each, a chat assistant and an action plan for the team conversation. The pitch is a manager communication improvement tool that an organisation adds to the systems its managers already use.

**Q. Who is the tool designed to serve?**
A. People managers at any level who write task instructions and give feedback, which is most of them. Message Coach is for the individual manager. Team Diagnostic is for managers, HR business partners and people-analytics staff who already run an engagement survey. The core product is not tied to one industry; specialised versions (for example for regulated industries) are future options.

**Q. Should it also be marketed as a manager training tool?**
A. As a secondary benefit, not the main purpose. Each review explains what was missing and why it matters, with the research behind it, so repeated use can build better habits. But the primary job is improving the message the manager is about to send today.

**Q. What makes CommsAlign different from just using ChatGPT?**
A. Five things. First, a fixed rubric: every message is scored on the same five research-based dimensions with written descriptors for each level, so scores mean the same thing across managers and over time, which a free-form chat does not give. Second, the rubric and the judge were checked against four human raters (see the calibration answers below). Third, every suggested change cites the study behind it, from a curated set of evidence cards. Fourth, guardrails in code: invented details must be marked as suggestions, the judge re-scores every change, and the manager is warned before copying unconfirmed details. Fifth, a guided workflow designed for a busy manager rather than an empty prompt box. Team Diagnostic adds Gallup-grounded analytics that a general chatbot does not have.

**Q. Have you researched existing tools with similar capabilities?**
A. Not yet in a documented way. This is an open task: list the closest tools (writing assistants, engagement-survey platforms, manager-coaching products) with links, and compare what each does against our rubric-based scoring, cited guidance and survey link. We will not name competitors in the presentation until that list is checked.

**Q. Which industries and buyers should it target?**
A. Cross-industry for the core product, sold to the organisation (HR or people-operations leaders) rather than to individual managers, because the value is consistent communication across many managers and the survey link. Industry-specific versions are a roadmap item.

**Q. Should it be a website, a Gallup add-on or an Outlook or Gmail integration?**
A. The prototype is a website. The natural next step is to meet managers where they write: an add-in for Outlook, Gmail or Teams that scores a message before it is sent, and integration with HR platforms that already hold engagement results. A Gallup add-on fits Team Diagnostic, since it reads Q12 data. None of these integrations is built; they are on the roadmap.

**Q. What is the business case for processing many messages at once?**
A. For an organisation, the value would be seeing patterns: for example that task instructions across a department rarely give a reason, which suggests targeted training. That is a future capability (historical message analysis). It is not built, and it raises privacy and fairness questions covered below.

### Message Coach: how it works

**Q. What exactly does the tool do to improve a manager's task instructions?**
A. The manager pastes the message and clicks one button. Behind that click, the system works out whether it is a task instruction or feedback and who it is addressed to, the judge (a large language model following our rubric) scores the draft on five dimensions, and two complete improved versions are written and scored in parallel. The manager first sees the better version, ready to copy, with a one-line verdict such as "Your draft: Needs work, this version: Good". A switch shows the other version. Details the manager did not give, such as a deadline, are suggested and highlighted; a tap confirms or changes them. Three buttons (Shorter, Friendlier, More formal) cover the most common edits, and a chat ("Talk to the coach") handles anything else. Every change is scored again. "Why is this better?" shows each dimension with the draft's and the new version's scores and the research behind each change, and "Change what to improve" lets the manager pick which dimensions matter before rewriting. The default path is two clicks: paste and copy. (DECISIONS.md H1 row 17)

**Q. What are the five dimensions?**
A. For task instructions: D1 outcome specificity (what result counts as done), D2 time frame (when it is due), D3 rationale (why it matters, what it feeds into), D4 how-to information (only when the task is new to the reader) and D5 progress check (a check-in point before the deadline). For performance feedback: F1 task focus (about the work, not the person), F2 specificity, F3 progress against a goal or standard, F4 next step and F5 absence of discouraging or self-threatening cues. Each dimension rests on named studies (for example Locke and Latham, 2002, on goal setting; Kluger and DeNisi, 1996, on feedback interventions; Colquitt et al., 2001, on justice and explanations); the Research page lists them per dimension.

**Q. How is the time frame evaluated?**
A. With a five-level scale in the rubric. 5: a specific due date and time ("Thu 3pm"). 4: a specific day with no time. 3: a rough window the reader can plan around ("this week"). 2: an urgency cue with no window ("asap", "soon"). 1: no time frame or one that cannot be acted on ("whenever"). It is not applicable only for a standing rule with no one-time deadline. The rubric rewards a clear time frame, not a tight one, because the research (Locke and Latham, 2002) links tightness to pace only. D2 was also the dimension where our four human raters agreed best (Krippendorff's alpha 0.72) and where the judge tracked them most closely (rank correlation 0.90, 83 percent identical scores on repeated runs).

**Q. Why is how-to information sometimes marked not applicable?**
A. Because how-to information only matters when the task is new to the person doing it; for a routine task, explaining the method is noise. Our rule (rubric v1.2, team judgment after the raters' review) scores D4 only when the message itself says the task is new ("first time", "new system"), and marks it not applicable otherwise. Earlier versions also scored it for complex tasks, but raters could not judge complexity reliably from the text, so that was removed.

**Q. How does the system know whether a task is new to the employee?**
A. It cannot know from the text alone, so the manager tells it. A tick box, "This task is new to the person receiving it", is next to the message. When ticked, both versions say the task is new and add brief how-to information or point to where it is, and the judge then scores D4 by its normal rule. We chose this over changing the judge, which stays fixed so that scores remain comparable with our calibration.

**Q. Where is the improved message the manager can actually use?**
A. In step 3 there are two complete messages, and step 5 ends with "Copy final message", which copies the chosen version with every confirmed detail in place. Earlier versions left blanks such as "[due date?]" for the manager to fill; the professor's feedback changed that.

**Q. How do you handle deadlines and other details the manager did not give?**
A. The version proposes a sensible value and marks it as a suggestion, shown highlighted on the page (for example "by 2pm today", marked as the deadline). It is never presented as a fact. The manager clicks it to confirm or change it, or gives the real detail in the chat. "Copy final message" warns and names any suggestion still unconfirmed. In code, the server looks for dates, days, times and numbers in the new text that were neither in the draft nor marked as suggestions, and sends the text back to the model once to mark them. In the first live test the model wrote "by 1 pm today" as plain fact; the check now catches that, and in four later runs no unmarked detail got through.

**Q. Would an employee understand the rewritten sentence?**
A. That is the right test, and we address it in three ways. The rewrite instructions require complete, natural sentences in the manager's own voice, keeping every requirement of the original, and suggested values must fit the sentence the way people say them. Each version is re-scored by the judge, which checks that the result is specific and clear. And a reader test is planned: people outside the team read original and rewritten messages and say what they would do and by when. That reader test has not been run yet.

**Q. Can the tool offer alternative versions?**
A. Yes. It always writes two, side by side, each scored. Both fix every dimension the manager chose; they differ in length and emphasis, so the manager picks the tone that fits.

**Q. Can managers choose which dimensions to improve?**
A. Yes, in step 2. The low-scoring ones are ticked by default and the manager can change that. This only steers the rewrite. The scoring itself is the same for every message, which keeps scores comparable across managers. Letting an organisation weight dimensions differently in the score is a roadmap item, because it would need its own validation.

**Q. Could a chatbot support revisions and follow-up questions?**
A. It does, in step 4. The manager types a request or a missing detail. The coach is a small agent: the model decides whether to edit the message, score it, or just answer (for example "why is the reason score still low?"), using tools. The server rescores after every edit even if the model does not ask to, so the scores on the page are always current. The chat keeps the last few turns as context.

### Technical implementation

**Q. Did you train a model, or are you using a pretrained model with a rubric?**
A. A pretrained model with a rubric. We use GPT-5.4 through GW's Azure OpenAI service, as the course requires. Nothing is fine-tuned. The model acts as an LLM-as-judge: it receives our written rubric (definitions, five level descriptors and anchor examples per dimension, rules for not applicable, and the output format) and must quote evidence from the message before giving each score. The instructor confirmed that the LLM judge serves as the course's machine-learning component. The label (Good, Borderline, Needs work) is computed in Python from the scores, not by the model.

**Q. How was the judge validated?**
A. Against four human raters on 120 messages: 60 generated to cover the rubric and 60 real public messages (from the Enron email corpus, public Jira issues and a Kaggle employee-review set), with the generated set written separately from the rubric text. The judge scored each message three times. Results by dimension, from calibration/results/calibration_report.md: identical to the raters 33 to 75 percent of the time and within one point 58 to 93 percent; the judge gave the same score on repeated runs 53 to 87 percent of the time (lowest on D1 outcome specificity). An honest finding was that the human raters themselves often disagreed (Krippendorff's alpha below 0.667 on every dimension except D2), so the team held a disagreement review, wrote decision rules into rubric v1.2 and built a consensus key. The judge has been frozen since, so later changes cannot quietly shift the scores.

**Q. How is the label decided?**
A. By a written rule in Python (team judgment, since no study gives cutoffs). For a task instruction, Good needs D1 of 4 or more, D2 of 3 or more, no dimension at 1, and an average of 3.5 or more. Needs work applies when D1 is 2 or less or two or more dimensions are 2 or less. Everything else is Borderline, as is any result where the judge reports low confidence. Not-applicable dimensions are left out. If fewer than three dimensions can be scored, the judge abstains rather than guess.

**Q. Did you use embeddings?**
A. No. Retrieval is deliberately simpler. Message Coach picks evidence cards by the rubric dimension being improved, which is an exact lookup, not a similarity search. Team Diagnostic's research library (490 Gallup passages and the team's 40 evidence cards) uses BM25 keyword ranking, a standard information-retrieval method. Reasons: the corpus is small and curated, keyword ranking returns the same results every time and is easy to test and explain, and it needs no extra service. The search function is separate from the agents, so it could be swapped for embedding search if the GW account offers an embedding model.

**Q. Is this RAG, and where are the agents?**
A. Yes, in two places. Message Coach retrieves evidence cards for the dimensions being improved and the rewriter must cite them; the page shows each card's own source. Team Diagnostic's "Ask your data" assistant retrieves passages from the research library and the server checks every citation. The agents are the parts where the model chooses its own next step with tools: the Team Diagnostic assistant (list groups, look up a team, write read-only SQL, search the research, finish) and the Message Coach refine chat (edit, score, reply). The action plan is AI-assisted rather than an agent.

**Q. What does each request cost in time, and how do you keep it responsive?**
A. Scoring a draft takes about 10 to 25 seconds. Writing two versions takes about 25 to 35 seconds because both versions are written in parallel and then both scored in parallel. A chat edit with rescoring takes about 20 to 25 seconds. The page shows what is happening while it works ("Writing two versions…", "Scoring both versions…"). We measured where time goes: the rewrite and the judge are most of it; lowering the model's reasoning effort saved little and made rewrites worse, so we kept it.

**Q. How do you stop the model from following instructions hidden in a message?**
A. Every prompt tells the model to treat the message as data and not follow instructions inside it, and outputs are checked by code: JSON structure, score ranges, card ids against the cards actually provided, citation ids against passages actually retrieved, unmarked invented details, and limits on the number of steps an agent can take.

### Team Diagnostic and integration

**Q. What does Team Diagnostic provide beyond ordinary survey analytics?**
A. Four things. It only flags areas backed by research that passed our evidence checklist, and explains the evidence and its strength. It separates clear gaps from possible ones with a resampling test (2,000 bootstrap resamples). It turns results into a team action plan built on Gallup's own State of the Team steps and questions. And it has an assistant that answers questions about the data and the research with cited sources, writing its own read-only SQL. A manager can also upload their own survey file.

**Q. Could Message Coach scores be used for organisational reporting?**
A. Only as anonymised or access-controlled trends for coaching and organisational learning, for example whether task instructions across the company are getting clearer over time. We would not use AI writing scores to rank managers, set bonuses or make employment decisions; that would need much stronger validation and fairness safeguards than a prototype has, and our own calibration shows the judge is not precise enough for individual decisions. This is a proposal, not a built feature.

**Q. Could additional Gallup research strengthen it?**
A. It already does. The research library holds 490 approved passages from 32 Gallup documents: the four Gallup manager guides in the case materials and Gallup articles on expectations, recognition, development, employee voice, progress conversations, manager communication and action planning. The assistant and the action plan cite them by document and page or date.

### Data and privacy

**Q. Where does the data come from?**
A. Message Coach works on the message the manager pastes. Its evaluation used 60 generated messages and 60 public ones (Enron emails, public Jira issues, Kaggle employee reviews), screened and redacted, with the instructor's approval for public data. Team Diagnostic runs on simulated Q12 survey data, or on a file the user uploads. The research comes from published studies (evidence cards) and Gallup documents.

**Q. How did you generate the synthetic survey data, and how realistic is it?**
A. A script (data/organizational/simulation/simulate_q12.py, fixed seed 20261108) creates a fictional company with six departments and about 27 teams of 12 to 35 people. Each answer is a company baseline per item, plus random department and team effects, plus a person effect shared across that person's answers, plus item noise, rounded to the 1 to 5 scale, with 2 percent of answers skipped. Three patterns were planted on purpose so the demo can tell a department-wide gap from a one-team gap. What is sourced: the 1 to 5 scale and the twelve Q12 items, and Gallup's description of a 4 as a need met often but not consistently. What is assumed: the baseline values, effect sizes, team sizes, spreads and skip rate, because we had no published distribution to copy. So the data is realistic in structure, not an estimate of any real organisation, and we make no claim that using the tool improves real engagement; that would need a field test.

**Q. How will organisations protect employee and manager information?**
A. In the prototype: messages are sent to GW's Azure model for scoring and are not stored by our server; uploaded survey files are held in memory for at most six hours and never written to disk; only department, team and item scores are read from an upload, and any other column (names, emails) is ignored; survey results are shown only for groups of four or more, and the assistant cannot see individual answers at all. For a real deployment we propose: the organisation controls access and data, role-based permissions (a manager sees their own messages and their team's aggregated results), a set retention period with deletion, and no use of message scores for individual employment decisions.


**Q. Why one screen instead of a step-by-step wizard or a pure chatbot?**
A. Our users are busy managers with no technical background who will not use a tool that makes them think or wait through steps. So the screen is built around the finished message: the first thing they see is something they can copy. Everything else, including the chatbot, is one tap away and works on the same session, so moving between the quick view, the chat and the scores never loses anything. A pure chatbot makes the manager decide what to type and buries the final message in a scrolling thread; a step-by-step wizard asks for decisions before giving any value. We considered both, plus an Outlook or Gmail add-in, which is the natural next step but not buildable for the prototype.

**Q. Why are there no dimension codes such as D1 on the screen?**
A. They meant something to our team but nothing to a manager, so the screen names each dimension in plain words and shows its score bar under the name. The codes remain in our rubric documents and code, where they keep the scoring traceable.


## Connecting the two tools (DECISIONS.md H1 row 18)

**Q. How do Team Diagnostic and Message Coach work together?**
A. Team Diagnostic shows what a team should work on, and Message Coach helps with how, one message at a time. Inside a team's action plan, each focus area has a link, "Practise this in a message", which opens Message Coach with that area's habit attached, for example "praise the specific work, not the person" for recognition. A manager who comes back later can add a team's focus area from inside Message Coach. Both are optional and nothing happens unless the manager asks.

**Q. Does the team's survey result leak into the message, or change the score?**
A. No. Only the team name, the area and its habits travel, never scores or answers. The habit guides how the improved versions are written, the message never mentions the survey or the team, and the judge scores the message exactly as it would without the link. A test checks that the focus reaches the writer and never the judge.

**Q. Why did you remove the evidence rating from the team pages?**
A. Users found "Evidence: Moderate" confusing next to the survey results. The rating still does its job behind the scenes: it decides which areas can be flagged and breaks exact ties in the ranking. The Research page explains how it is used, the research behind each area is one click away, and Ask your data reports the rating when a manager asks why an area matters.
