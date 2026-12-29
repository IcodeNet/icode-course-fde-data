# Data pipelines for AI

- **Goal:** move a customer's data into AI systems the way production teams do, in Python, so that every number the AI step reads can be trusted and traced to its source.
- **What we build:** the first version of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor), the sixth of iCode's logistics portfolio projects (the projects iCode builds for logistics and lists on [icode.net](https://icode.net)), for acme-logistics, an invented freight company, and its carriers.
- **Why:** shippers and freight forwarders lose part of their freight spend to billing errors (wrong weight tiers, charges billed twice, old fuel surcharges, fees nobody agreed), because nobody can check thousands of invoice lines by hand against rate cards and delivery records. At the end you can show an employer or a customer a working, tested pipeline that finds those errors to the penny, with the evidence for each.

A customer asks for AI on its data, and the data is not ready for it. Each carrier sends its own file layout, one sends a file twice, the same shipment's reference is typed three ways, some amounts are in euros and some weights in tonnes, the events that prove a driver waited arrive days late, and drivers' names sit in free-text notes. A model given that data answers as confidently as when the data is right. This course teaches the work that decides whether the AI is right, and it all happens before any AI step.

**The goal:** land each file once and read it against a data contract; keep money exact with its currency and weights with their units; remove copies and join on messy keys without multiplying money; do the same work in SQL with [DuckDB](https://duckdb.org/docs/) (a SQL database that runs inside your program), in [dbt](https://docs.getdbt.com/) (SQL queries built into tested tables in the right order) and in [PySpark](https://spark.apache.org/docs/latest/api/python/) (Python for Apache Spark, which spreads the work over many machines) when the customer's platform asks for it; consume a stream of late and out-of-order events from [Kafka](https://kafka.apache.org/documentation/) (a system that carries streams of events between programs); record where every number came from; stop a bad load with quality checks; reconcile the totals and report every difference to finance; and keep personal data out of the model.

**Who it is for:** people who have finished [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python), course 1 of the track, or who already work the way it teaches. The capstone gates its findings with [Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals), course 5, and its one model step uses structured output from [Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models), course 2. No SQL, Kafka or Spark experience is needed. This course links back to the earlier courses rather than teaching them again.

**Free and offline.** There is no account, no API key and no charge. Every test reads invented files beside the step's code, so the tests run offline, give the same answer every time and cost nothing. Kafka is played in the tests by a fake that delivers events on cue; a real broker (the program that carries the events), such as Redpanda on your own computer, is optional. The capstone's one model step is played by recorded replies; trying a real model is optional, free with Ollama, or with your own key in a step marked **paid-optional**, read from the environment and never committed. Every company, invoice, consignment, price and person is made up. `npm run setup` installs the packages the lessons use into the course's own Python environment, at the versions pinned in [`pyproject.toml`](pyproject.toml) and [`requirements.lock`](requirements.lock).

Every lesson connects a concept, the theory with links to official sources, check questions with explained answers, and a coding task with tests, in [Icode Workshop](https://github.com/IcodeNet/Icode-workshop), the course engine. The plan of the whole course is [`docs/course-plan.md`](docs/course-plan.md).

## The lessons

| # | Lesson | The idea | You build | Status |
|---|---|---|---|---|
| 0.1 | Start here | The goal, the main terms and the path, and what makes a data contract a promise a test can check | A check of each source's contract, and of the promised key on six rows from a draft of a carrier's file | Written |
| 0.2 | An invoice check that is not evidence yet | "Every line is within the rate card" can rest on lines read twice, lines that match nothing, euros added to pounds and events that arrived after the check | An audit of the finance team's check from the files behind it | Written |
| 0.3 | Recap | What Module 0 solved | | Written |
| 1.1 | Land each file once | A file is known by the SHA-256 hash of its bytes, not its name: the same bytes again are a copy, a corrected file a new version | A landing area that stores each file once, with a manifest of hash, size, source, arrival time and version | Written |
| 1.2 | Read with an explicit schema | Polars and pandas guess types, so 0007012 becomes 7012 and the code NA goes missing; read as text, then cast by the contract | Text reads in Polars and pandas, and a cast that keeps every failure with its reason | Written |
| 1.3 | The contract as code | Required fields, kinds, agreed codes and the key as checks on every row; quarantine, never drop | A quarantine table, and a load whose counts always add up | Written |
| 1.4 | Schema drift | A renamed or new column found from the header before the load, and a new contract version agreed with the owner | A drift check, the version for each file by its landing time, and a refusal that says what changed | Written |
| 1.5 | Recap | What Module 1 solved | | Written |
| 2.1 | Money in minor units, with its currency | Whole pence with their currency, read with `Decimal` (a float loses pennies), rounded per line or per invoice, half up or half even, as the rate card says | Exact money that refuses to add pounds to euros, and an invoice total rounded where the card says | Written |
| 2.2 | Exchange rates on the right date | Each euro line at the rate of its invoice date, the last rate before a weekend and never the next one, and a rate too old refused | A conversion that keeps the rate and its date beside the result | Written |
| 2.3 | Weights and chargeable weight | Kilograms and tonnes to one unit, volumetric weight from a pallet's size and the carrier's divisor, and the larger of the two | The chargeable weight of every consignment | Written |
| 2.4 | The rate card as data | Weight tiers with exact bounds checked for gaps and overlaps, a fuel surcharge by delivery date, and the agreed fees | A rate card file both sides agree, and the tier and surcharge for any line | Written |
| 2.5 | The agreed price of a line | The price the card gives for each line, every step in words, and a fee not on the card agreed at nothing | An invoice checked line by line, with every difference and its evidence | Written |
| 2.6 | Recap | What Module 2 solved | | Written |
| 3.1 | Copies and corrections | A copy repeats a line's key and content; a later version of the same file corrects a line; any other disagreement waits for a person; a credit note is a line, never a deletion | October's 26 landed rows resolved to 13 lines, with totals per currency | Written |
| 3.2 | Keys written many ways | References, postcodes and carrier names written one way by rules tested on every variant seen, the original kept beside the key, and no key for a value that only looks close | Normalised keys beside the values as written | Written |
| 3.3 | Joins that do not multiply money | Count the rows per key on each side before joining; refuse many to many; keep unmatched lines with an anti join; check the rows and pence after | A join to the shipments that loses nothing and counts nothing twice | Written |
| 3.4 | Near matches, with a person to decide | A similarity score from RapidFuzz, a threshold, a money limit, and ties never settled by order | A review queue as a table, with a reason on every row | Written |
| 3.5 | Recap | What Module 3 solved | | Written |
| 4.1 | SQL over the files with DuckDB, and Parquet | The same questions in SQL, with the same answers as Polars; `= NULL` and `NOT IN` lose the line with no key; each landed CSV kept once as Parquet, every column as text | Unmatched lines and totals in SQL, checked against Polars, and a Parquet copy of each landed file | Written |
| 4.2 | Window functions: one row per key | `ROW_NUMBER` in a written order with no ties, so the kept row is the same in any load order | The shipments table built from the transport system's updates | Written |
| 4.3 | Models in dbt: staging, then marts | One staging model per source types each column once; the mart reads only models, with `ref`, so a fix in staging reaches it, and dbt builds them in that order | A dbt project on DuckDB, run with no network, of every line priced by its weight tier | Written |
| 4.4 | Tests and contracts in dbt | `unique`, `not_null` and `accepted_values` stop the build before the mart; a `relationships` test from the lines to the shipments names every unmatched line as a warning; a contract refuses a column of the wrong type | Tests and a contract that check every build | Written |
| 4.5 | The same job in PySpark, and when you need it | Spark moves rows between partitions, so nothing may rely on row order; the same answers as DuckDB, row for row; and why this customer does not need Spark yet | The pricing job in PySpark, in local mode (needs Java) | Written |
| 4.6 | Recap | What Module 4 solved | | Written |
| 5.1 | A consumer you can restart | Store each event, then commit its Kafka offset, so a crash repeats events instead of losing them; a store keyed by `event_id` keeps each once; Kafka played by a fake that crashes on cue | A consumer of the delivery events into SQLite, with Redpanda on your computer optional | Written |
| 5.2 | Event time and processing time | Each event in the UK month it happened, not the month it reached us; British Summer Time moves a month's bounds by an hour | A moment's month, a month's UTC bounds, and October's events by month | Written |
| 5.3 | Out of order: watermarks | The watermark is now minus the contract's lateness limit; a month closes when its end reaches it, whatever order its events arrive in | Each month's state at a moment: closed, open, and the late events | Written |
| 5.4 | Late events: corrections, not silence | A late event adds a new version of its month's report, with what changed and why; no version finance has seen is changed | Versioned reports and corrections that are safe to repeat | Written |
| 5.5 | Detention from events, joined to invoices | A visit is an arrival and the departure that follows it at the same address; free time per visit; a missing departure waits while its month is open | Each detention line backed, not backed, or waiting for evidence, with its reason | Written |
| 5.6 | Recap | What Module 5 solved | | Written |
| 6.1 | Lineage on every number | Lineage added as each file is read, kept for both sides through a join, and the rule's version on every priced line | Priced lines that trace back to their file, row, contract and rule in one call | Written |
| 6.2 | Quality checks as code | Completeness, validity, uniqueness and range checks, each with a severity (warn or stop) and an owner; an empty load proves nothing | Checks run on whole loads, tested on recorded loads | Written |
| 6.3 | Freshness and volume per source | The newest load of each source against its contract: on time, big enough, and an alert for a source that sends nothing | Late, thin and missing alerts for each source's owner | Written |
| 6.4 | A quality gate before any AI step | A load that fails a stop check is never read; the AI step reads the newest load that passed, by its name and version | The gate's record of every load, and the AI step's input | Written |
| 6.5 | Recap | What Module 6 solved | | Written |
| 7.1 | Control totals | Each invoice's lines, header and remittance compared per carrier, invoice and currency; a missing total is not zero; netting lets an overcharge hide an undercharge, so the month ties out only when every invoice does | Control totals with every difference explained to the penny, in words | Written |
| 7.2 | The reconciliation report for finance | Every line in exactly one group (agreed, overcharged, undercharged, unmatched, waiting for evidence, refused), explained from its lineage; the groups add up to the control total | One report per carrier, month and currency that ties out | Written |
| 7.3 | Personal data in a freight pipeline | Which fields are personal data, minimisation, pseudonyms from a keyed hash (HMAC) and not a plain hash, and redaction before any AI step, as the UK regulator (the ICO) explains the UK GDPR | Pseudonymised, redacted delivery notes with only the fields the AI step needs | Written |
| 7.4 | Keeping and deleting | A written retention schedule in calendar months; delete or anonymise; erasure on request that never changes a total finance has seen | The rows due on any day, and an erasure with a list of every change | Written |
| 7.5 | Recap | What Module 7 solved | | Written |
| 8.1 | The brief, the contracts and the success criteria | The [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor)'s brief as numbers agreed before the build, each with an owner: two shares to reach, one to stay under, and three gates of zero; a number not measured is never met | A check that the criteria can be signed against, verdicts, and the sign-off line | Written |
| 8.2 | Three carriers and the event stream | Each file landed once by its hash, read by the contract version in force when it landed, every row accepted or quarantined; events stored before their offset is committed | Landing, a contract version that refuses a layout nobody agreed yet, the rules on every row, and a consumer that loses nothing through a crash | Written |
| 8.3 | Invoices that arrive as text | One model step, played by recorded replies: structured output, every line found on the invoice and the lines added up against its total, and every line held to the same contract as a file | The text invoice's lines, or the reasons a person must read it | Written |
| 8.4 | Prices and matches | The latest update of each consignment, by moment and with no ties, and a join that counts the shipments per key first, keeps unmatched lines and checks rows and pence after | Every line matched to one shipment, or kept unmatched | Written |
| 8.5 | Every difference, to the penny | Each carrier's own card: chargeable weight, tier, surcharge by date, rounding half up or half even, detention for proven minutes only, and no fee agreed that the card does not hold, whatever was paid before | A finding for every line, with the steps finance can check | Written |
| 8.6 | Lineage, the quality gate and the report | A gate on every load; no line from a load that failed it; every line checked once by its file and row; a control total read from the loads; every quarantined row and warning listed | Finance's report per carrier, month and currency, every line in one group with its lineage | Written |
| 8.7 | A dispute for a person to approve | The model sent only the lines and their evidence, with names as keyed pseudonyms and UK mobile numbers removed, by step 7.3's own redaction; the draft checked; sent only with a named approval of its exact text | A dispute email that names nobody and waits for a person | Written |
| 8.8 | Gated, and handed over | A golden set with answers worked out by hand, the brief's six numbers measured from the evidence, and a gate on every change, as course 5 teaches | The evidence pack and the handover note | Written |
| 8.9 | Recap | What Module 8 solved | | Written |

The # column is the step number that the workshop shows: the module, a dot, and the step's place in the module.

## Where this course fits

It is course 6 of the **forward deployed AI engineer** track. A forward deployed engineer works inside a customer's organisation: they find the problem, build a working AI system, take it into production and stay until the customer's team has adopted it.

1. [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python): the engineering under every AI system.
2. [Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models): calling hosted models safely.
3. [MCP servers and agent skills for customer systems](https://github.com/IcodeNet/icode-course-fde-agents): giving agents safe access to a customer's systems.
4. [Retrieval in the enterprise](https://github.com/IcodeNet/icode-course-fde-retrieval): finding the right passage in a customer's own documents.
5. [Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals): proving the system works before release, and watching it after.
6. **This course:** moving a customer's data into AI systems, in batches and as streams, so the numbers can be trusted. Its capstone builds the first version of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor).
7. [Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship): containers and deployment where the customer runs things.
8. [The field engagement](https://github.com/IcodeNet/icode-course-fde-capstone): a whole engagement, from first meeting to handover.

## What you need

- **Python 3.12 or later**, from [python.org](https://www.python.org/downloads/).
- **Node.js 22.13 or later**, with npm. You write Python; Node.js runs Icode Workshop.
- **Git.**
- **Java 17 or later, for step 4.5 only**, from [Adoptium](https://adoptium.net/) (free). PySpark runs on it; `java -version` checks it. Without it, step 4.5's first test fails with a message that says how to install Java, its other tests are skipped, and every other step works without Java. `npm run help` and `npm run doctor:python` check it too. The dev container for GitHub Codespaces includes Java 21.
- **Optional: [Ollama](https://ollama.com/download)**, to try the capstone's model step on a real model for free. `npm run local-model` checks it and prepares the course's model. No test needs it.

## Start

```sh
git clone https://github.com/IcodeNet/icode-course-fde-data.git
cd icode-course-fde-data/course
npm run help     # shows the set-up step by step; it only looks, so run it whenever you are unsure
npm run setup    # installs the course engine and a private Python environment in course/.venv
npm run doctor   # checks the engine, Node.js, Python and the packages, and prints a one-line summary
npm run doctor:python   # the Python checks line by line, with whether Java (for step 4.5) and Ollama run (both optional)
npm start        # opens the workshop at http://127.0.0.1:5173
```

Run every `npm` command in the `course` folder. `npm run setup` installs the exact package versions from `requirements.lock` into a virtual environment, a private folder of Python packages, so nothing is installed system-wide. It then checks that the installed versions are the ones the lock pins (`icode/lock_check.py`); pip checks a package's hash, its fingerprint in the lock, only when it downloads it, so to reinstall everything from the lock, delete `course/.venv` and run `npm run setup` again.

Pick a lesson, edit **Your code**, then choose **Run tests**. Your work is saved in `course/.workshop/`, which git ignores. **Reset your code to the starter** brings the starter back and keeps a backup.

Each lesson has commands to run yourself, in the step's own folder:

```sh
cd course
source .venv/bin/activate                          # Windows: .venv\Scripts\activate
cd .workshop/tracks/python/playgrounds/02          # the step's folder: 02 for step 0.2
python main.py
```

The folder is the step's ID; [`docs/authoring.md`](docs/authoring.md#reserved-ids) lists every ID with its step number.

### Run it in the cloud (GitHub Codespaces)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/IcodeNet/icode-course-fde-data)

The dev container comes with Node.js 22, Python 3.12 and Git. When the codespace is created it runs `cd course && npm run setup`; each time a client attaches, the workshop starts and opens in a browser tab (port 5173). Keep the forwarded ports private, the default. A codespace runs under your own GitHub account and uses its monthly allowance ([how Codespaces use is measured](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces)). Stop it when you take a break. Your progress in `course/.workshop/` lives in the codespace, not in git, so pushing does not save it, and deleting the codespace deletes your progress. Before you delete it, download that folder or copy the files you want to keep.

## Course commands

From `course/`:

| Command | What it does |
|---|---|
| `npm run help` | A set-up tutorial in the terminal: shows what is done, explains each step and gives the next command. It changes nothing |
| `npm run setup` | Installs the engine and the Python environment, with Pydantic, packaging, pytest, uv, ruff and mypy |
| `npm run doctor` | Checks the engine, Node.js, Python, the packages and the uv, ruff and mypy commands, and prints a one-line summary. A missing Java or Ollama is only a warning, so the summary does not name it |
| `npm run doctor:python` | The Python checks, one line each, with a warning when Java 17 or later (for step 4.5) or Ollama does not run, and what to do about it |
| `npm run local-model` | Optional: checks Ollama, starts it, and downloads the course's free model, llama3.2. It installs no program itself |
| `npm start` | Starts the workshop |
| `npm run validate` | Checks the course structure and the check questions |
| `npm run typecheck` | mypy in strict mode on each solution's code, then `ruff check` and `ruff format --check` |
| `npm test` | Checks that every starter fails, every solution passes, and the learner journey works. Each step runs within its own time limit, the one a learner gets: 15 seconds, or the `testTimeoutSeconds` in its `lab.json`. On a computer without Java 17 or later, it checks step 4.5 for the failing Java test and its message instead |
| `npm run test:tools` | Unit tests for the course's runner scripts, then the repository's own tests |
| `npm run test:browser` | The learner journey in the real workshop, in a headless browser (`npx playwright install chromium` once first) |
| `npm run certificate -- --name "Your name"` | Issues a certificate once every coding task passes |

The repository's own tests, in [`tests/`](tests/), check that the pins agree, that every step has the same tests and given files in its starter and solution, that every function a learner writes starts with the exact `Not implemented: <name>` message, that no file holds anything that looks like a key, that a step which could reach a paid service says so, that the course opens with its goal, and that each lesson's tests catch the bugs planted in copies of its solution.

## Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request: the link checker's unit tests and a JSON check of the manifests (`verify`), then set-up, the doctor, `typecheck`, the tooling and repository tests, `validate`, the engine acceptance and the browser acceptance (`course`). No step needs provider access, an API key, a broker or a warehouse. Set-up and the browser install (`npx playwright install --with-deps chromium`) download packages, so they need the network; the tests after them do not. [`.github/workflows/links.yml`](.github/workflows/links.yml) checks external links in changed Markdown files on pull requests, and every link every night.

## Reporting a problem

In the workshop, the flag in each step header (**Report a problem with this step**) opens a new issue with the step and versions filled in. You can also open one from [Issues](https://github.com/IcodeNet/icode-course-fde-data/issues/new/choose). Never include keys, tokens or personal data.

## Licence

[MIT](LICENSE), copyright iCode.net Limited.
