A customer's AI is only as right as the data under it. This course teaches the work that happens before any AI step, in Python, for acme-logistics, an invented freight company, with every test offline and at no cost.

**The goal.** Build the first version of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor): it checks every carrier invoice line against the agreed rate card and the delivery records, and gives finance the exact overcharge with its evidence, because nobody can check thousands of lines by hand. On the way: files landed once and read against data contracts, exact money and units, copies removed and messy keys joined, SQL, dbt and PySpark, a stream of late and out-of-order events, lineage, quality checks, reconciliation, and personal data kept out of the model. Afterwards you can show an employer or a customer a working pipeline whose numbers a finance team trusts.

**The main terms.**

| Term | The question it answers |
|---|---|
| Batch and stream | Does the data come as files, or as a flow of events? |
| Data contract | What does a source promise about its data, and who answers for it? |
| Key and deduplication | Which fields identify one row, and how do we keep one copy? |
| Join on messy keys | How do we match two sources that write the same reference differently? |
| Money and units | How do we keep amounts and weights exact, never mixing currencies or units? |
| Event time, late events and watermarks | When did it happen, when did it reach us, and how long do we wait for late events before we report? |
| Lineage and quality checks | Where did this number come from, and is this load fit to use? |
| Reconciliation and personal data | Do the totals agree, and what may the AI step see about people? |

**Tools you will meet:** Polars and pandas (Python libraries for tables of data), DuckDB (a SQL database inside your program), dbt (SQL built into tested tables in order), PySpark (Python for Apache Spark, for data spread over many machines), Kafka (a system that carries streams of events) and, optionally, Redpanda (a Kafka-compatible broker on your own computer). Step 0.1 explains each.

**Where this course fits.** It is course 6 of the forward deployed AI engineer track, after [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python), whose conventions it uses, and [Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals), whose quality gate scores the capstone. Course 7, [Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship), comes next and runs the pipeline where the customer runs things.

**What is ready:** Module 0, the opening and an invoice check that is not evidence yet, and Module 1, ingestion, schemas and contracts: each file landed once, read without guessing, checked against its contract with a quarantine, and refused when its layout changes; and Module 2, money and units: exact money with its currency, exchange rates on the right date, chargeable weight, the rate card as data and the agreed price of every line; and Module 3, deduplication and joins on messy keys: copies removed and corrections applied by a written rule, keys written one way, joins that count nothing twice and lose nothing, and near matches sent to a person. Module 4, SQL, dbt and PySpark, is ready too: SQL over the files with DuckDB, Parquet, one row per key with a window function, a dbt project with tests and a contract, and the same job in PySpark. So is Module 5, streams: a Kafka consumer you can restart, events in the UK month they happened, a watermark from the contract's lateness limit, corrections for late events, and every detention line checked against the events. So is Module 6, lineage and data quality: every number traced to its file, row, contract and rule, quality checks with a severity and an owner, freshness and volume per source, and a gate before the AI step. So is Module 7, reconciliation and personal data: control totals that cannot net a mistake away, a report for finance that ties out, drivers kept out of the AI step with keyed pseudonyms and redaction, and a retention schedule with an erasure that leaves every total alone. So is Module 8, the capstone: the freight invoice and rate-card auditor, from the brief and its success criteria to the evidence pack and the handover note.

**Before you start:** you need course 1, or the same skills, and Python 3.12 or later from [python.org](https://www.python.org/downloads/) (`python3 --version` checks it). `npm run setup` installs the course's packages into its own environment, and `npm run doctor` checks them. No API key, broker or warehouse is needed. Step 0.1, **Start here**, explains everything in full.

**Java, for step 4.5 only.** PySpark runs on Java 17 or later, which `npm run setup` does not install. `java -version` checks it; if it is missing, install a free one from [Adoptium](https://adoptium.net/). Without it, step 4.5's first test fails with a message that says how to install Java, its other tests are skipped, and every other step works without it.

**Optional, free: a real model on your computer.** [Ollama](https://ollama.com/download) runs open models locally, for a learner who wants to try the capstone's one model step on a real model. No test needs it. `npm run local-model` checks it, starts it, and downloads the course's model, llama3.2; if Ollama is missing, it says how to install it.

**Not sure what is set up?** Run `npm run help` in the `course` folder. It shows what is done, explains each step and gives the next command. It changes nothing.

**New to Icode Workshop?** Watch the [short video](https://cdn.jsdelivr.net/gh/IcodeNet/Icode-workshop@bd0797be1fec09676fd2e42664b6fc4026d1062d/docs/video/workshop-how-it-works-90s.mp4) (1 minute 24 seconds).
