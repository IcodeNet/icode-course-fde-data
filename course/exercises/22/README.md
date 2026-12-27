# Exchange rates on the right date

## Concept

Step 2.1 keeps every amount in its currency and refuses to add pounds to euros. That is safe, and it leaves Acme Euro Transport's invoices unusable: acme-logistics reports in pounds, so every euro line has to be converted, and the question is at which rate. Use today's rate and October's invoice is worth a different number of pounds every time the report runs, so nobody can reproduce it next month. Use the rate of the invoice date and the next question arrives at once: invoice AET-3302 is dated Saturday 31 October, and nobody publishes a rate on a Saturday.

`rates.json` is a table of invented daily rates, not real market rates: how many pounds one euro bought at the end of each working day, as acme-logistics' bank might publish them. `lines.csv` holds seven invented euro lines from Acme Euro Transport, one dated a Saturday, one a Sunday, one on a bank holiday, and one two weeks after the last rate before it. These are Acme Euro Transport's own invoices; step 0.2's two euro lines, in Acme Haulage's file, are a separate finding about a currency the contract did not allow.

## Theory

**The rate of the invoice date.** The finance team agrees one rule with the auditors: each line is converted at the rate published on its invoice date. The same line then gives the same pounds whenever the report runs, and anyone can check it against the table.

**No rate that day: the last one before it, never the next one.** A weekend or a bank holiday has no rate of its own. A line dated Saturday takes Friday's rate, the last rate known when the invoice was raised. Monday's rate did not exist yet on Saturday, so using it would mean the result depends on something that happened later; and if the rates are loaded again after Monday, the Saturday line would change. The rule is the same as "the latest surcharge on or before the delivery date" in step 2.4.

| Invoice date | Rate used | Why |
|---|---|---|
| Thursday 29 October | 29 October | its own rate |
| Saturday 31 October | Friday 30 October | the last rate before it |
| Sunday 1 November | Friday 30 October | the last rate before it, not Monday's |
| Monday 28 December | Thursday 24 December | 25 and 28 December are bank holidays in 2026 |
| Friday 20 November | none: refused | the last rate before it is 6 November, 14 days earlier |

**A rate that is too old is a missing rate.** A weekend leaves a gap of 2 days, and a bank holiday weekend 4. A gap longer than that (`MAX_AGE_DAYS`, 4) means the rates were not loaded, and converting at a fortnight-old rate would hide that. `rate_on` refuses, with the date, so a person loads the missing rates.

**Keep the rate and its date beside the result.** A converted amount carries the original euros, the rate and the day the rate was published, so anyone can see that the Saturday line used Friday's rate and repeat the sum. Module 6 records the same facts as each number's lineage.

**Rounding.** The pounds are rounded to whole pence, half up, as step 2.1 rounds: 1,000 cents at 0.8705 is 870.5 pence, which becomes 871 pence, and a credit of 1,000 cents becomes -871 pence.

**At work, the rates come from a source the customer names**, such as its bank or a central bank's published reference rates (the European Central Bank publishes [euro reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) each working day), loaded each day with a check that no working day is missing. The rule is written down with finance: which source, which time of day, and what a missing day takes.

## Check questions

```question
id: why-not-todays-rate
prompt: Why is each line converted at the rate of its invoice date, not today's rate?
options:
  - Because today's rate is always higher
  - Because the same line then gives the same pounds whenever the report runs, and anyone can check it against the published table
  - Because today's rate is not in the table
answer: Because the same line then gives the same pounds whenever the report runs, and anyone can check it against the published table
explanation: >-
  A report that changes each time it runs cannot be checked or reproduced. The invoice date fixes the rate once.
```

```question
id: sunday-rate
prompt: An invoice is dated Sunday 1 November. Rates exist for Friday 30 October and Monday 2 November. Which rate does it take?
options:
  - Monday's, because it is closer
  - Friday's, because it is the last rate before the invoice date, and Monday's did not exist yet
  - Neither, so the line is refused
answer: Friday's, because it is the last rate before the invoice date, and Monday's did not exist yet
explanation: >-
  Monday is closer (1 day after, against Friday's 2 days before), and the rule still takes Friday's: the latest rate
  on or before the date, never a later one. Taking the next day's rate makes the result depend on something that
  happened after the invoice.
```

```question
id: too-old
prompt: The last rate in the table is 6 November, and a line is dated 20 November. What should the conversion do?
options:
  - Use the 6 November rate, because it is the last one before the date
  - Refuse, because a rate 14 days old means the rates are missing, and a person should load them
  - Use today's rate
answer: Refuse, because a rate 14 days old means the rates are missing, and a person should load them
explanation: >-
  A weekend or bank holiday gap is at most 4 days. A longer gap is a missing load, and converting at an old rate
  would hide it.
```

```question
id: keep-the-rate-day
prompt: In your own words, why does a converted amount keep the day of the rate it used, not only the rate?
answer: >-
  Because the rate's day can differ from the invoice date, for a weekend or a holiday. With the day kept, anyone can
  find the rate in the published table and repeat the sum; without it, a Saturday invoice converted at Friday's rate
  looks like a mistake.
explanation: >-
  It is the evidence for the number. Module 6 calls it lineage.
```

## Hands-on

`main.py` holds the `Money`, `Rate`, `Converted` and `Line` models, `load_rates`, `load_lines`, `to_money` and `MAX_AGE_DAYS`. Write two functions, and read `test_main.py` first:

- `rate_on(rates, day)` returns the rate published on `day`, or the latest one before it, at most `MAX_AGE_DAYS` older, and refuses otherwise.
- `convert(amount, day, rates)` converts a euro amount to pounds at that rate, half up, keeping the rate and its day.

Press **Run tests**. Red at the start is normal; the tests of the given rates and of the given `to_money` pass from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/22   # this step's folder: 22 is step 2.2
python main.py
```

It converts the seven lines, each with the rate and the day it came from, and refuses the one with no recent rate.

## Recap and next

Every euro line now becomes pounds at the rate of its own date, with the rate and its day kept, and a missing rate is refused rather than guessed. **Next:** step 2.3 turns weights in kilograms and tonnes, and pallets that take space, into the one weight a carrier prices by.
