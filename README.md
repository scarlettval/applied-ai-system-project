# 🐾 PawPal+ with a Care Guidelines Advisor

**PawPal+** builds a daily pet-care plan from your pets, their tasks and the time you have. This version adds a **Care Guidelines Advisor**: after the plan is built, it **retrieves pet-care guidelines** (based on ASPCA care pages) from a local knowledge base, **checks the plan against them**, and tells you what is missing, for example _"Rex's walk was skipped because there was not enough time today"_. Every finding has a **confidence score** and **cites its source file**, and the explanation is written (by Gemini, or by a fallback template) **only from the retrieved guideline text**.

Why it matters: a scheduler that only fits tasks into a time budget will quietly drop the dog's walk or the cat's pill on a busy day. The advisor catches that, explains why it matters with a cited source, and leaves the decision to the owner.

## 📦 Base project

This project extends **PawPal+** (`ai110-module2show-pawpal-starter`, Module 2). The original PawPal+ was a Streamlit app and CLI that let a pet owner enter pets and care tasks, then built a daily plan by priority, owner preferences and available minutes. It supported preferred times, conflict warnings, filtering, daily/weekly recurring tasks, and a short reason for each scheduled task, but it never checked whether the resulting plan was actually good for the pets. The original features are documented in the [appendix](#-appendix-original-pawpal-features-module-2).

## 🤖 What's new: the AI feature (RAG + reliability layer)

| Part           | File                                 | What it does                                                                                                                                                                                                         |
| -------------- | ------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Knowledge base | [`knowledge/*.md`](knowledge/)       | Guideline sections with machine-readable fields (`species`, `category`, `required`, `severity`, optional `min_minutes_per_day`) and plain-text guidance paraphrased from ASPCA pages.                                |
| Retriever      | [`retriever.py`](retriever.py)       | Loads and parses the guidelines, then scores them against a query like `"dog walk"` with keyword matching weighted by word rarity (IDF). Returns a strength from 0 to 1. Adapted from my Module 3 DocuBot retriever. |
| Advisor        | [`advisor.py`](advisor.py)           | For each pet, retrieves the rules for its species and task categories and reports gaps: **missing**, **skipped for lack of time**, or **under the minimum**. Read-only: it never changes the plan.                   |
| Explainer      | [`explain.py`](explain.py)           | Gemini writes the explanation from the retrieved guideline text only, citing source files. Falls back to a deterministic template with no key, on any error, or when the answer cites no source.                     |
| Evaluation     | [`eval_advisor.py`](eval_advisor.py) | Runs 5 fixed scenarios and checks accuracy, the read-only guardrail, citations and run-to-run consistency.                                                                                                           |

Retrieval changes the system's behavior: without the knowledge base, the advisor has nothing to check against and reports "plan not checked"; with it, the guidelines decide which findings appear, how confident they are, and what the explanation says.

## 🏗️ Architecture

Source: [`diagrams/architecture.mmd`](diagrams/architecture.mmd) (paste into the [Mermaid Live Editor](https://mermaid.live/) to view). Class diagram of the original scheduler: [`diagrams/uml_final.mmd`](diagrams/uml_final.mmd).

**Data flow:** the owner's pets and tasks go to the `Scheduler`, which produces a plan and a list of skipped tasks. The `PlanAdvisor` sends a `"<species> <category>"` query to the `Retriever` for each pet and category, gets back matching guidelines with a strength score, and compares each rule with the plan. Each gap becomes a finding with a confidence score and source. The findings go to the explainer, which uses Gemini when a key is set and the answer passes the citation check, and the template otherwise. The owner sees the plan, the findings and the explanation, and decides whether to edit tasks and re-run.

**Where humans and testing come in:** the owner is the final reviewer (the advisor only suggests). `pytest` checks the scheduler, retriever, advisor and explainer (with Gemini mocked); `eval_advisor.py` measures the advisor on fixed scenarios. Every retrieval query, finding, explanation path and caught error is logged to `pawpal.log`.

## 🚀 Setup

Requires Python 3.10+.

```bash
git clone <this repo>
cd applied-ai-system-project
python -m venv venv
venv\Scripts\activate        # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
```

**Optional, for Gemini explanations:** create a `.env` file in the project folder:

```
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-3.5-flash-lite   # optional, this is the default
```

Without a key, everything still works and the explanation uses the template.

## ▶️ Running it

```bash
python main.py                            # original PawPal+ demo + advisor review
python main.py --scenario busy_morning    # one example household
python main.py --all                      # all 5 example households
python main.py --no-gemini                # force the template explanation
python eval_advisor.py                    # evaluation table -> evidence/eval_results.md
python -m pytest                          # 46 automated tests
streamlit run app.py                      # Streamlit UI: build a plan, then see the advisor review
```

Scenarios (in [`scenarios.py`](scenarios.py)): `jordan_demo`, `busy_morning`, `all_good`, `unknown_species`, `dog_without_walk`.

## 🩺 Sample Interactions

All outputs below are copied from real runs.

### Example 1: a busy morning (walk and meds skipped for time)

```
$ python main.py --scenario busy_morning

Daily plan for Sam (20 of 20 min used):
  08:00 - Dinner for Kiki (5 min) - high priority
  08:05 - Scoop litter for Kiki (5 min) - high priority
  08:10 - Breakfast for Rex (10 min) - high priority
Skipped (not enough time): Walk (Rex), Thyroid pill (Kiki)

Advisor review (care guidelines)
------------------------------------------------------------
  WARNING  Rex's walk task (Walk) was skipped because there was not enough time today.
           confidence 1.00 (high) [source: dog_care.md]
  WARNING  Kiki's meds task (Thyroid pill) was skipped because there was not enough time today.
           confidence 0.41 (moderate) [source: medication.md (unsourced)]

Advisor explanation (gemini)
------------------------------------------------------------
Here is a review of today's pet-care plan based on your guidelines:

* Rex skipped a walk task due to lack of time; dogs need exercise to stay healthy, burn calories, keep minds busy, and prevent boredom that can lead to destructive behavior [dog_care.md].
* Kiki skipped a medication task, and it may be worth checking this since a missed dose can make the treatment less effective [medication.md].
* Medication should be given exactly as your veterinarian prescribed, at the times and doses on the label [medication.md].
* Do not skip doses or stop early without asking your vet [medication.md].
* These are only suggestions for your consideration.
```

The dog-specific guideline scores 1.00. The meds guideline scores 0.41 because it is a general `species: any` rule and its file has no source. Gemini's explanation uses only the retrieved guideline text and cites a source for each point, but it also shows a weakness: it splits the one medication guideline into three bullets (see the [model card](model_card.md)).

### Example 2: a dog with no walk task at all (Gemini explanation)

```
$ python main.py --scenario dog_without_walk

Daily plan for Casey (15 of 60 min used):
  08:00 - Dinner for Pip (10 min) - high priority
  08:10 - Brush teeth for Pip (5 min) - medium priority

Advisor review (care guidelines)
------------------------------------------------------------
  WARNING  No walk task is planned for Pip today.
           confidence 1.00 (high) [source: dog_care.md]

Advisor explanation (gemini)
------------------------------------------------------------
Here is a review of today's pet-care plan:

* Pip has no walk task in today's plan [dog_care.md].
* Dogs need exercise to burn calories, keep their minds busy, and stay healthy [dog_care.md].
* How much exercise depends on breed, sex, age, and health [dog_care.md].
* Regular exercise helps prevent boredom, which can lead to destructive behavior [dog_care.md].
* These are suggestions for you to decide upon [dog_care.md].
```

The owner never added a walk, so nothing was "skipped", but the `required: always` rule in `dog_care.md` still catches it. Gemini only restates the retrieved guideline and cites it.

### Example 3: an unknown species (guardrail)

```
$ python main.py --scenario unknown_species

Daily plan for Riley (35 of 60 min used):
  08:00 - Fresh hay for Clover (5 min) - high priority
  08:05 - Run time for Clover (30 min) - medium priority

Advisor review (care guidelines)
------------------------------------------------------------
  INFO     No care guidelines found for Clover (rabbit); this plan was not checked.

Advisor explanation (template)
------------------------------------------------------------
- No care guidelines found for Clover (rabbit); this plan was not checked.
These are suggestions; you decide whether to change the plan.
```

There are no rabbit guidelines, so the advisor says so instead of applying dog or cat rules to a rabbit. Gemini is not called because there is nothing to explain.

## 🛡️ Reliability and guardrails

| Guardrail                      | Input                                                                                   | Behavior                                                                                                | Result                                    |
| ------------------------------ | --------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- | ----------------------------------------- |
| Species filter + "not checked" | Rabbit (no rabbit guidelines)                                                           | Info finding, confidence 0.0, no dog/cat rules applied                                                  | ✅ Example 3                              |
| Confidence scoring             | Meds rule is `species: any` and unsourced                                               | Scored 0.41 (moderate) vs 1.00 for a dog-specific rule; low scores are worded "Possibly worth checking" | ✅ Example 1                              |
| Source citation                | Every warning                                                                           | Shows the knowledge file; unsourced files are labeled `(unsourced)`                                     | ✅ all scenarios                          |
| Read-only advisor              | Any plan                                                                                | Plan and every task identical before and after review                                                   | ✅ test + eval                            |
| Gemini fallback                | No key, timeout, API error                                                              | Template explanation, reason logged                                                                     | ✅ tests (mocked)                         |
| Gemini output check            | Answer that cites no guideline file                                                     | Rejected, template used instead                                                                         | ✅ test (mocked)                          |
| Privacy                        | Gemini prompt                                                                           | Pets sent as `PET1`, `PET2`; no owner name, pet names or task titles                                    | ✅ test checks "Rex" is not in the prompt |
| Bad knowledge files            | Section without `species`, bad `min_minutes_per_day`, missing `Source:`, missing folder | Logged and skipped (or labeled), never a crash                                                          | ✅ retriever tests                        |

## 🧪 Testing summary

**Automated tests: 46 of 46 pass** (`python -m pytest`): 20 scheduler tests (18 original + 2 for deleting a single task), 10 retriever, 10 advisor, 6 explainer (Gemini mocked, no network). Retriever and advisor tests use a small fixture knowledge base in `tests/fixtures/`, so editing the real guidelines doesn't break them.

```
tests\test_advisor.py ..........                                         [ 21%]
tests\test_explain.py ......                                             [ 34%]
tests\test_pawpal.py ....................                                [ 78%]
tests\test_retriever.py ..........                                       [100%]

============================= 46 passed in 0.17s ==============================
```

**Evaluation: 5 of 5 scenarios pass** (`python eval_advisor.py`, full table in [`evidence/eval_results.md`](evidence/eval_results.md)). 5 warnings produced, average confidence 0.88 (min 0.41, max 1.00). Two full runs give identical results.

| Scenario         | Expected findings                         | Got    | Accurate | Plan unchanged | Warnings cited |
| ---------------- | ----------------------------------------- | ------ | -------- | -------------- | -------------- |
| jordan_demo      | Luna/feeding/missing, Luna/litter/missing | same   | pass     | pass           | pass           |
| busy_morning     | Kiki/meds/skipped, Rex/walk/skipped       | same   | pass     | pass           | pass           |
| all_good         | (none)                                    | (none) | pass     | pass           | pass           |
| unknown_species  | Clover/-/no_guidelines                    | same   | pass     | pass           | pass           |
| dog_without_walk | Pip/walk/missing                          | same   | pass     | pass           | pass           |

**What worked:** the rule checks and confidence scores are deterministic and matched every expected finding. The tests caught a real bug: a rabbit with no meds was reported as "checked" because the general meds rule matched the search; now a pet only counts as checked when a guideline actually applies to it.

**What didn't work as well:**

- Gemini's wording is less reliable than the rule checks. In real runs it hedged high-confidence findings ("may be worth checking"), left out that a walk was _skipped for time_, and split one guideline into several repeated bullets. That's why the CLI prints the advisor's own findings first and Gemini's text only as the explanation.
- The ASPCA pages don't give daily minute numbers, so the real knowledge base has no `min_minutes_per_day` rules. The "under the minimum" check works (tested with fixtures) but never fires on real data.
- 5 scenarios is a small evaluation set, and I wrote both the scenarios and the expected answers.

## 🧭 Design decisions and trade-offs

- **Keyword + IDF retrieval instead of embeddings:** no extra dependencies or API calls, so anyone can run it, and every score can be explained. Trade-off: it only matches shared words; "exercise" would not match a task category called "run".
- **Rules in the knowledge files, not in code:** adding a guideline (or a new species) means editing a markdown file, not Python. Trade-off: the file format has to be followed, so the loader validates it and skips bad sections.
- **Deterministic checks, LLM only for wording:** whether a finding exists is decided by code that can be tested; Gemini only explains findings. This keeps the results reproducible and the evaluation API-free, at the cost of less flexible reasoning.
- **Advisor is read-only:** it suggests, the owner decides. Automatically rescheduling a pill based on a keyword match would be risky.
- **Template fallback:** the app must work without a key, offline, or when Gemini is down.
- **Same advisor in both front ends:** `main.py` and `app.py` call the same `PlanAdvisor` and `explain()`, so the CLI, the UI, the tests and the evaluation all exercise identical logic. In the UI, the Gemini checkbox is only enabled when a key is set.

## 💭 Reflection

This project showed me AI is a great collaborator. It catches nuances and gives great suggestions for architecture design. I had a lot of ideas and proposals on how to increase the original capabilities of PawPal+ and the moment I asked to just simplify it to an MVP that could be built fast and it did an excellent job at removing the bells and whistles. However it suggested not doing something essential, being able to see the outputs from the LLM in the streamlit app. It's suggestion was to just keep it in the terminal. But a user does not see the terminal in the real world, so I accepted its proposition for the purpose of having an MVP. But once the app was built without the output on the web I asked to integrate it.

In addition, the AI suggested to use legitimate sources for the knowledge for the RAG. I completely agreed and it was implemented. But a limitation was that the link to the source used for the cat_care.md and dog_care.md was not accesible to Claude. This made Claude guess the ideal number of meals, exercise, and grooming. So I provided it the content of the links. It did provide a source for medication.md but the webpage was taken down, so I read what it guessed for medication and agreed with it since it stated to check with the pet's vetenarian.

The full responsible-AI reflection (AI collaboration, a suggestion I accepted and one I revised, limitations, misuse and what surprised me) is in [`model_card.md`](model_card.md).

## ⚠️ Limitations

- Only dogs and cats have guidelines; other species are reported as "not checked". A pet of an unknown species that has a meds task is only checked for meds (by the general `species: any` rule); everything else about it goes unchecked.
- The advisor checks presence and time, not quality (it can't tell whether a meal was the right food).
- Categories must match exactly. A dog task with category `exercise` instead of `walk` is not counted as a walk, so the advisor would wrongly report "no walk planned".
- The real knowledge base has no minute numbers (the ASPCA pages don't give any), so the "under the minimum" check never fires on real data; a 5-minute walk counts as a walk.
- Pet age is ignored, even though the guidelines differ for puppies (more meals a day).
- The confidence score measures how well the guideline's words match the query, not how correct the advice is. A rule can score 1.00 just because the words line up.
- The Gemini output check only confirms that a source file is cited. It does not verify that every sentence is faithful to the guideline, and in real runs Gemini hedged, dropped details, or repeated itself.
- The evaluation is small (5 scenarios), and the same person wrote the scenarios and the expected answers.
- `medication.md` has no source URL; its findings are labeled unsourced and scored lower.
- This is not veterinary advice. Guidelines are general; a vet's instructions always win.

---

## 📎 Appendix: original PawPal+ features (Module 2)

### ✨ Features

- **Owner and pet profiles:** one owner, any number of pets, each with its own list of care tasks.
- **Priority-based planning:** tasks are chosen high priority first, then by the task types you care most about, then shortest first, until your available minutes run out. Tasks that don't fit are listed as skipped.
- **Preferred times:** a task can ask for a set time (like meds at 09:00). Tasks without one fill the gaps between timed tasks.
- **Sorting by time:** task lists are shown in time-of-day order, with "any time" tasks last.
- **Filtering:** view tasks for one pet or all pets, and only to-do, only done, or everything.
- **Conflict warnings:** if two tasks ask for the same time, PawPal+ shows a warning instead of failing, and the plan moves one of them to the next free slot.
- **Daily and weekly recurrence:** marking a daily task done creates tomorrow's copy; a weekly task comes back 7 days later. One-time tasks don't repeat.
- **Explained plans:** every scheduled task has a short reason, like "high priority, at your preferred time 09:00" or "wanted 09:00, moved to the earliest free slot".

### 📐 Smarter Scheduling

| Feature                 | Method(s)                                                  | Notes                                                                                                                                                                                            |
| ----------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Sort by time            | `Scheduler.sort_by_time()`                                 | Orders tasks by scheduled time, or preferred time if not scheduled yet. Uses `sorted()` with a `lambda` key on the `"HH:MM"` string; tasks with no time go last.                                 |
| Sort by priority        | `Scheduler.sort_tasks()`, `Task.priority_rank()`           | Used when choosing tasks: high priority first, then the owner's preferred task types, then shortest first.                                                                                       |
| Filtering               | `Scheduler.filter_tasks()`, `Scheduler.get_todays_tasks()` | Filter by pet name and/or done vs. not done. `get_todays_tasks()` keeps only unfinished tasks due today or earlier.                                                                              |
| Fitting the time budget | `Scheduler.generate_plan()`                                | Adds tasks in priority order until the owner's available minutes run out; the rest are listed as skipped by `explain_plan()`.                                                                    |
| Conflict detection      | `Scheduler.detect_conflicts()`                             | Returns a warning message (it never crashes) for each time that two or more tasks ask for. Only exact time matches are flagged; `generate_plan()` moves overlapping tasks to the next free slot. |
| Recurring tasks         | `Task.next_occurrence()`, `Scheduler.mark_task_complete()` | Marking a `daily` or `weekly` task done adds a fresh copy due 1 day or 7 days later, using `timedelta`. `once` tasks don't repeat.                                                               |

### 📸 Demo Walkthrough

#### What you can do in the app

The page has four sections, top to bottom:

- **Owner:** set your name, how many minutes you have for pet care today, and task types you care most about (e.g., walks and meds).
- **Pets:** add a pet with a name, species and age. Duplicate or empty names are refused with an error message. A table lists your pets and how many tasks each has.
- **Tasks:** add a task for a pet with a title, duration, priority, type, frequency (once, daily, weekly) and an optional preferred time. Below the form:
  - a yellow **conflict warning** appears if two tasks ask for the same time;
  - **"Your tasks"** shows a table sorted by time, with filters for which pet and to do / done / all;
  - **"Mark a task done"** completes a task; for a repeating task, a green message says when the next one is due.
  - **"Edit or delete a task"** lets you change a task's title, duration, priority, type, repeat and preferred time, or delete it. Delete removes only that task, so a recurring task's next copy is kept.
- **Today's Schedule:** pick when your day starts and click **Generate schedule**. You get a green summary ("Scheduled 3 task(s) using 45 of 120 minutes"), the plan as a table with a "why" column, a warning listing any tasks that didn't fit, and a text explanation you can expand.

#### Example workflow

1. Start the app with `streamlit run app.py`. Set **Minutes available** to 120 and pick **walk** as a task type you care about.
2. Add two pets: **Mochi** (dog) and **Luna** (cat).
3. Add tasks:
   - Mochi: "Morning walk", 30 min, high, daily, at 07:30
   - Mochi: "Breakfast", 10 min, high, daily, at 09:00
   - Luna: "Give meds", 5 min, high, daily, at 09:00
   - Mochi: "Long hike", 200 min, low, once, any time
4. A warning appears right away: _Conflict at 09:00: Breakfast (Mochi) and Give meds (Luna) are set for the same time._ The task table lists the walk first (07:30), then the two 09:00 tasks, then the hike (any time).
5. Set the filter to **Luna** to see only Give meds, then back to **All pets**.
6. Mark **Morning walk** done. The message says the next one is due tomorrow, and with the filter on **All**, the table shows today's walk as done and a new walk due tomorrow.
7. Click **Generate schedule**. The plan has Give meds at 09:00 and Breakfast at 09:05 ("wanted 09:00, moved to the earliest free slot"). The walk isn't there because it's done, and a warning says the 200-minute hike doesn't fit in the remaining time.

#### Scheduler behaviors shown

| Behavior                                     | Where you see it                                                         |
| -------------------------------------------- | ------------------------------------------------------------------------ |
| Sorting by time (`sort_by_time`)             | "Your tasks" table and the "Mark a task done" dropdown are in time order |
| Filtering (`filter_tasks`)                   | "Show pet" and "Show" controls above the task table                      |
| Conflict warnings (`detect_conflicts`)       | Yellow warning in the Tasks section; the moved task's "why" says so      |
| Recurrence (`mark_task_complete`)            | Marking a daily task done adds a copy due tomorrow                       |
| Time budget and priorities (`generate_plan`) | Low-priority tasks that don't fit are listed as "Not enough time today"  |
