# Authoring a course

A short guide to building a course from this template. The engine's own reference is `docs/course-authoring.md` in the [Icode Workshop repository](https://github.com/IcodeNet/Icode-workshop), with check questions in `docs/check-questions.md` and actions, indicators and sidecars in `docs/course-operations.md`.

All commands run in `course/`.

## How the course is laid out

```text
course/
  course.json              title, repository, tracks, modules and step order
  exercises/NN/
    lab.json               title, description, runtime, entry, test script
    README.md              the lesson
    problem/               failing starter (main.py), tests (test_main.py), pytest.ini, given files (invoices, events, rate cards)
    solution/              passing solution, the same tests, pytest.ini and given files
  icode/                   runner scripts, the Python environment (python-env.mjs, with lock_check.py, which checks the installed versions against requirements.lock) and the engine pin (engine.json)
pyproject.toml             the course's libraries and tools, pinned exactly, and the ruff settings for the repository
requirements.lock          every Python package, pinned; `npm run setup` installs it into course/.venv
tests/                     the repository's own tests: pins, step shape, library behaviour and planted bugs
```

Learners see step numbers within each module (`0.1`, `1.1`): the number at the start of the module title, a dot, and the step's position in the module. Folder IDs are internal two-digit IDs, unique across the course.

The rule for folder IDs: a block per module, ascending, recap last; never reuse an ID a published course has used, so gaps are fine. Each module owns the block `M0`–`M9`, where M is its number (Module 1 owns `10`–`19`, Module 2 owns `20`–`29`). Its steps take IDs in ascending order, and its recap is the module's last step. A new course starts each block at its first ID, with Module 0 starting at `01`. Once a course is published, keep its step IDs. Step IDs rise in order within a module; only the recap may sit out of order. Never reuse an ID a published course has used. To add a step later, pick an unused ID that keeps the order. Numbering steps with spare IDs between them (for example `10`, `12`, `14`) leaves room. The engine keeps a learner's saved code, completion and recap answers under the step ID: renumbering a published step loses them, and reusing an old ID shows one step's saved work on another. Write a step as its learner number, such as step 1.2, and give the folder ID only where a path needs it.

### Reserved IDs

Every folder ID this course uses, with its learner number. Add a line when a step is added, and never take a line out: an ID stays reserved once a published course has used it.

| Folder ID | Step | Title |
|---|---|---|
| `01` | 0.1 | Start here: the goal, the terms and the path |
| `02` | 0.2 | An invoice check that is not evidence yet |
| `09` | 0.3 | Recap: what we learned (Module 0) |
| `10` | 1.1 | Land each file once |
| `12` | 1.2 | Read with an explicit schema |
| `14` | 1.3 | The contract as code |
| `16` | 1.4 | Schema drift |
| `19` | 1.5 | Recap: what we learned (Module 1) |
| `20` | 2.1 | Money in minor units, with its currency |
| `22` | 2.2 | Exchange rates on the right date |
| `24` | 2.3 | Weights and chargeable weight |
| `26` | 2.4 | The rate card as data |
| `28` | 2.5 | The agreed price of a line |
| `29` | 2.6 | Recap: what we learned (Module 2) |
| `30` | 3.1 | Copies and corrections |
| `32` | 3.2 | Keys written many ways |
| `34` | 3.3 | Joins that do not multiply money |
| `36` | 3.4 | Near matches, with a person to decide |
| `39` | 3.5 | Recap: what we learned (Module 3) |
| `40` | 4.1 | SQL over the files with DuckDB, and Parquet |
| `42` | 4.2 | Window functions: one row per key |
| `44` | 4.3 | Models in dbt: staging, then marts |
| `46` | 4.4 | Tests and contracts in dbt |
| `48` | 4.5 | The same job in PySpark, and when you need it |
| `49` | 4.6 | Recap: what we learned (Module 4) |
| `50` | 5.1 | A consumer you can restart |
| `52` | 5.2 | Event time and processing time |
| `54` | 5.3 | Out of order: watermarks |
| `56` | 5.4 | Late events: corrections, not silence |
| `58` | 5.5 | Detention from events, joined to invoices |
| `59` | 5.6 | Recap: what we learned (Module 5) |
| `60` | 6.1 | Lineage on every number |
| `62` | 6.2 | Quality checks as code |
| `64` | 6.3 | Freshness and volume per source |
| `66` | 6.4 | A quality gate before any AI step |
| `69` | 6.5 | Recap: what we learned (Module 6) |
| `70` | 7.1 | Control totals |
| `72` | 7.2 | The reconciliation report for finance |
| `74` | 7.3 | Personal data in a freight pipeline |
| `76` | 7.4 | Keeping and deleting |
| `79` | 7.5 | Recap: what we learned (Module 7) |
| `80` | 8.1 | The brief, the contracts and the success criteria |
| `81` | 8.2 | Three carriers and the event stream |
| `82` | 8.3 | Invoices that arrive as text |
| `83` | 8.4 | Prices and matches |
| `84` | 8.5 | Every difference, to the penny |
| `85` | 8.6 | Lineage, the quality gate and the report |
| `86` | 8.7 | A dispute for a person to approve |
| `87` | 8.8 | Gated, and handed over |
| `89` | 8.9 | Recap: what we learned (Module 8) |

The free IDs `03`–`08`, `11`, `13`, `15`, `17`, `18`, `21`, `23`, `25`, `27`, `31`, `33`, `35`, `37`, `38`, `41`, `43`, `45`, `47`, `51`, `53`, `55`, `57`, `61`, `63`, `65`, `67`, `68`, `71`, `73`, `75`, `77`, `78` and `88` leave room for steps added later.

## Plan the course

Write the plan before the lessons: problem, goal, main terms, before, lessons, ends with, next. [AGENTS.md](../AGENTS.md) has three worked examples and one to avoid, under "Plan a course from these examples".

## Write the opening first

Module 0 comes before every lesson. Its first step answers four questions for someone who has just arrived: what the course is for, what the main terms mean, how the lessons lead to the goal, and where the course sits on the path to becoming an AI engineer. Three paragraphs start with fixed words, which `npm test` looks for: **The goal.**, **The main terms.** and **Where this course fits.** Step 1.1 then starts by linking back to it. **The goal.** names what we set out to build, with the [portfolio repository](https://github.com/IcodeNet/icode-logistics-invoice-auditor) linked, and why: the customer's problem, and what the learner can show an employer or a customer afterwards. The README opens with the same three lines, **Goal**, **What we build** and **Why**; `npm run test:tools` checks both.

The workshop also has a home page, which opens before any step. It shows `course/exercises/README.md` above the outline, and the `subtitle` from `course.json` under the title. Put the same three paragraphs there in short: one sentence, a small table and a numbered list of the path are enough.

[Prompt engineering with local models](https://github.com/IcodeNet/icode-course-prompt-engineering/blob/main/course/exercises/00/README.md) is a complete example.

## Add a module

1. Reserve a block of step IDs for it, with room to grow (for example `20`–`29` for Module 2).
2. Add the module to `modules` in `course/course.json`. Its title starts with its number: `"Module 2 · Money and units"`.
3. Add its steps (below), ending with one recap.

## Add a step

1. Create `course/exercises/NN/` with:
   - `lab.json`: `schemaVersion` 1, `title`, `description`, `"runtime": "python"`, `"entry": "main.py"`, and an optional one-line `task`. The workshop runs `python3 -m pytest -q` in the step's folder, with `course/.venv` first on `PATH`.
   - `testTimeoutSeconds`, an optional field in `lab.json` (not a file), set only when a step's starter or solution needs more than the workshop's default limit, with room to spare. It says how long the step's tests may run before the workshop stops them, as a whole number of seconds from 1 to 600. Without it, a Python step's tests stop after 15 seconds. Measure both the step's starter and its solution, because `npm test` runs both under the same limit and needs the starter to finish as failed, not stopped; then set about twice the slower of the two, rounded up: the dbt and PySpark steps 4.3, 4.4 and 4.5 run in up to 42, 79 and 128 seconds on a busy computer and set 120, 180 and 300. `npm test` runs every step with its own limit, the one a learner gets. The field needs the engine at commit `a637631` ([Icode Workshop pull request 113](https://github.com/IcodeNet/Icode-workshop/pull/113)) or later, pinned in `course/icode/engine.json`; an older engine ignores it and keeps 15 seconds.
   - `README.md`: `# <title>`, then `## Concept`, `## Theory`, `## Check questions` (3–5 `question` blocks), `## Hands-on` and `## Recap and next`.
   - `problem/main.py`: every function to write has its docstring and one line, `raise NotImplementedError("Not implemented: <name>")`, and nothing else. List those functions under the step in `LEARNER_FUNCTIONS` in `tests/test_steps.py`; the test fails when a starter's message differs by a letter or a solution still raises it.
   - `problem/test_main.py`: pytest tests that are the specification. They need no network, no key and no money: they read invented files beside `main.py`, and a model is played by recorded replies (below).
   - Given data files, when the step needs them: carrier invoices and shipments as CSV, delivery events as JSON Lines (one event per line, every time with its UTC offset), rate cards and checks as JSON with an `_about` note that starts "Invented", or recorded replies (`recorded.json`: each entry is `{"status": ..., "headers": {...}, "body": {...}}`, with the body in the exact shape the provider's API sends and synthetic ids such as `msg_acme_…`).
   - `problem/pytest.ini`: `[pytest]` with `addopts = --tb=short`.
   - `solution/`: the same files, with a passing `main.py`. Every other file is identical to `problem/`; `tests/test_steps.py` checks it.
2. List the step in its module in `course/course.json`, in ascending ID order, before the module's recap.
3. Check questions are fenced `question` blocks of YAML (`prompt`, optional `options`, `answer`, `explanation`, optional `id`). Quote a value that contains `: `, or rephrase it. Prefer the option text as the `answer`, and give each question a stable `id`.

## Data, streams and the model in a test

Every test reads invented files and plays every outside system; none calls a provider, a broker or a warehouse.

- **Batch data** is a file beside `main.py`: CSV for what a customer's systems export, JSON for rate cards and checks, JSON Lines for events. Every company is acme-… or Acme …, and every amount is written the way the source writes it, so the lesson's code has to read it.
- **A stream** is played by an in-memory fake consumer that delivers records and offsets, and crashes on cue. Redpanda on the learner's own computer is optional and never needed by a test.
- **SQL, dbt and PySpark** run in the process or locally: DuckDB in the process, dbt on DuckDB, PySpark in local mode.
- **A model called through an SDK** is played as course 2 teaches ([step 0.2 of course 2](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/02/README.md)): an `httpx2.MockTransport` behind a client with a fake key and `max_retries=0`.

A lesson that shows a real model answer gives Ollama (`npm run local-model`) as the free way, and a paid key only as an extra, read from the environment, in a step marked `paid-optional`.

## Plant bugs

For each mistake a lesson warns about, add a case to `PLANTED` in `tests/test_planted_bugs.py`: the step, the mistake in a few words, a line of the solution's `main.py`, and the buggy line. The test copies the solution, plants the bug and expects the step's own tests to fail. If they pass, the specification has a gap: add a test to the step.

## Add a recap

Each module ends with exactly one recap step:

- `lab.json` has `"isRecap": true`, `"entry": "notes.md"`, a `task`, and no `testScript`.
- `problem/` and `solution/` each hold only `notes.md`, with the same content.
- `README.md` is titled `# Recap: what we learned` and has `## What each step solved` (the problem, our approach, and what changes in production, per step), `## Check questions` and `## Further reading`, and no `## Hands-on`.

## Mark a paid step

A step that can cost money declares `cost` in `lab.json`, and the workshop shows a notice in its header before anything is created:

```json
"cost": { "kind": "paid-optional", "note": "The live tests use cloud resources that cost money. The offline tests are free.", "link": "Cloud set-up and shutdown" }
```

`kind` is `paid` (the step itself uses paid resources) or `paid-optional` (only its live tests do). The lesson states what is created, how it is charged, how to shut it down and how to verify nothing remains. Set-up and shutdown scripts run as course actions in `course.json`, with a typed confirmation for anything destructive, and an indicator banner shows while resources exist (see the engine's `docs/course-operations.md`). A free course has none of these.

A paid **course** (one sold rather than free) is a separate matter: its repository is private and its `LICENSE` is replaced before anything is published.

## Microsoft Learn boxes (optional)

A step may list up to three Microsoft Learn pages in `learn` in its `lab.json`. `npm run learn:write` renders them as a "Learn alongside" box before the check questions, and `npm run test:tools` checks every list and box.

The box accepts Microsoft material only: pages on `learn.microsoft.com` and repositories in Microsoft's GitHub organisations (`HOSTS` in `course/icode/learn.mjs`). Link any other reading from the lesson text or the recap's Further reading. `RETIRED` in the same file lists retired Learn pages that still answer with status 200; keep it.

## Validate and test

```sh
npm run validate        # structure, manifests and check questions
npm run typecheck       # mypy --strict on each solution's code, then ruff check and ruff format --check
npm test                # starters fail on Not implemented, solutions pass, learner journey
npm run test:tools      # runner script unit tests, then the repository's own pytest
npm run test:browser    # the real workshop UI in a headless browser (npx playwright install chromium, once)
node --test ../scripts/check-links.test.mjs
node ../scripts/check-links.mjs --files exercises/NN/README.md   # links in one lesson
```

From the repository root, with the course's environment:

```sh
course/.venv/bin/python -m pytest       # the repository's own tests: pins, step shape, planted bugs
course/.venv/bin/ruff check .           # lint every starter and solution
course/.venv/bin/ruff format --check .
```

## Publish checklist

- [ ] The README has the course's own title, repository URL, licence, Codespaces badge and mission.
- [ ] No example step remains, and no lesson says "Example step".
- [ ] CI is green on `main`: `verify`, `course` and link health.
- [ ] Every step that can use a paid key declares `cost` with `"kind": "paid-optional"`, says what a call costs, and its tests pass without the key.
- [ ] No test and no CI step calls a provider.
- [ ] No secrets, personal data or real customer data; examples use synthetic data.
- [ ] Lessons are in the present tense.
- [ ] The learner review in [`learner-review-rubric.md`](learner-review-rubric.md) passes, with findings fixed or recorded.
- [ ] Free course: the repository is public and keeps the MIT licence. Paid course: the repository is private and carries its commercial licence.
