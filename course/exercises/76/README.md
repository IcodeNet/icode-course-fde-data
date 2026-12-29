# Keeping and deleting

## Concept

**The goal of this step:** decide from a written schedule how long each table keeps its rows and what happens to them then, find every row whose time is up, and erase one person's data on request, deleting or anonymising rows as the schedule says, without changing a single total finance has seen.

Step 7.3 keeps personal data out of the AI step. The pipeline's own tables still hold it: the delivery notes name drivers and recipients and give their phone numbers, the events carry the driver's pseudonym, and the AI step's inputs are kept to check its drafts. Keeping all of it for ever is the easy default and the wrong one. A driver who leaves the carrier can ask acme-logistics to erase their data, and the pipeline must be able to do it without breaking October's report.

| File | What it holds |
|---|---|
| `retention.json` | acme-logistics' retention schedule: for each table, what it holds, the date its keeping starts from, how many months it is kept, what happens then, which fields are personal data, and why |
| `tables.json` | Four small tables: step 6.1's 11 invoice lines, five of Module 5's delivery events with the driver's pseudonym, step 7.3's five delivery notes, and three inputs step 7.3 gave the AI step |

Everything is invented, including the schedule's periods, except the six years for invoice lines, which follow GOV.UK's rule for VAT records. The pseudonyms were made with the course's test key, `course-test-key-not-a-secret`, which is not a secret, so the tests can find them.

## Theory

**A schedule, written down.** Storage limitation is another of the UK GDPR's data protection principles. The ICO's guide to [storage limitation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/storage-limitation/) says: "You must not keep personal data for longer than you need it", "You need a policy setting standard retention periods wherever possible, to comply with documentation requirements", and "You should also periodically review the data you hold, and erase or anonymise it when you no longer need it". A **retention schedule** is that policy as data: one rule per table, with its reason. `expired` refuses a table with no rule, so a new table cannot be added without someone deciding how long it is kept.

| Table | Kept for | Then | Why (in this invented schedule) |
|---|---|---|---|
| `invoice_lines` | 72 months (6 years) | delete | GOV.UK: "You must keep VAT (Value Added Tax) records for at least 6 years" ([keeping VAT records](https://www.gov.uk/charge-reclaim-record-vat/keeping-vat-records)) |
| `events` | 24 months | anonymise | The evidence for detention charges, for as long as the carrier contract lets either side dispute them |
| `delivery_notes` | 13 months | delete | To answer a carrier's query about a delivery |
| `model_inputs` | 3 months | delete | To check the AI step's drafts for one quarter |

The periods are a business's own decision, for its own reasons; the law asks that each one can be justified. Only the VAT rule here comes from a published source, and it is not the only one for invoices: a limited company must also keep its records "for 6 years from the end of the last company financial year they relate to" ([company and accounting records](https://www.gov.uk/running-a-limited-company/company-and-accounting-records)), so a real schedule counts from the later of the two dates. This step counts from the invoice date to keep the sum simple.

**Months are calendar months.** Kept for 3 months from 6 October means until 6 January: the row may be kept on 5 January and is due on the 6th. A month is not 30 days: 72 months of 30 days is 2,160 days, which ends about a month before six years are up, and that row would be deleted before the law allows. When the later month is shorter, keeping ends on its last day: 31 October and 4 months is 28 February. Python's [`calendar.monthrange`](https://docs.python.org/3/library/calendar.html) gives the number of days in a month.

**Delete, or anonymise.** The ICO says that at the end you "can either erase (delete) it, or anonymise it". A delivery note is no use without the people in it, so it is deleted. A delivery event is evidence that a driver waited: it backs a detention charge finance has agreed, and its count is part of what finance has seen. So the schedule empties the driver's pseudonym and keeps the event. That removes the direct link to the driver; it does not by itself make the event anonymous. The event still names its consignment and its day, and the carrier, which knows its own rota, can say who drove. The ICO's [anonymisation guidance](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/) asks what anyone could reasonably use to identify a person, not only what the business holds. If the event is not anonymous, it is still personal data, and keeping it rests on the reason in the schedule: evidence for a dispute. The UK GDPR's [Article 17(3)(e)](https://www.legislation.gov.uk/eur/2016/679/article/17) is the usual basis: the right to erasure does not apply where the data is needed "for the establishment, exercise or defence of legal claims".

**Erasure on request, without changing a total.** People have a [right to erasure](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/individual-rights/individual-rights/right-to-erasure). The ICO says "The right is not absolute and only applies in certain circumstances", and "You have one month to respond to a request", which the law lets a business extend by two more months for complex or numerous requests. Deciding whether a request applies is a person's job, with advice; this step is the pipeline's part once the decision is made. `erase` finds every row that refers to the person in a table's personal fields: by their whole name, however it is written (so erasing "Reed" touches nobody, and never Tom Reed), or by their pseudonym, alone or inside a redacted note. It then deletes or anonymises each row, as the table's rule says. The invoice lines hold no personal data, so nothing in them changes, and the events are anonymised, not deleted, so `totals` gives the same pence per currency and the same events per kind before and after. Deleting the invoice lines of the consignments a driver delivered, or the events he was part of, would change numbers that finance has already reported and that the VAT rule requires to be kept.

**A new set of tables, and a list of changes.** Like `expired`, `erase` refuses a table with no rule, so a person's data cannot be left in a table nobody wrote a rule for. `erase` never changes the tables it is given. It returns new tables and every change it made (which table, which row, deleted or anonymised), so the change can be reviewed before it is applied, and the list records what was done without keeping the person's name.

**The law changes; check the source.** As in step 7.3, read the ICO's pages again when a customer's pipeline goes live; this lesson is not legal advice.

## Check questions

```question
id: thirty-days
prompt: A planted mistake works out "72 months" as 72 × 30 days. What goes wrong for an invoice line dated 10 October 2026?
options:
  - Nothing, because a month is about 30 days
  - It is due in September 2032, about a month before six years are up, so a VAT record is deleted before the law allows
  - It is kept for ever
answer: It is due in September 2032, about a month before six years are up, so a VAT record is deleted before the law allows
explanation: >-
  2,160 days from 10 October 2026 is 8 September 2032. Calendar months end on 10 October 2032.
```

```question
id: anonymise-events
prompt: Why does the schedule anonymise delivery events instead of deleting them when a driver's data is erased?
options:
  - Because events are small
  - Because the events back detention charges finance has agreed, so deleting them would change a total finance has seen; emptying the driver's pseudonym removes the direct link to the driver and keeps the evidence
  - Because the law forbids deleting events
answer: Because the events back detention charges finance has agreed, so deleting them would change a total finance has seen; emptying the driver's pseudonym removes the direct link to the driver and keeps the evidence
explanation: >-
  Erasure removes a person's data, not the business's records of what happened. An event with its pseudonym emptied
  may still identify the driver through the carrier's rota, so keeping it rests on the schedule's reason: evidence
  for a dispute.
```

```question
id: pseudonym-erase
prompt: The AI step's input M-001 never names Priya Shah; its note says "[person-8645082fa92d]". Why is it deleted when she asks to be erased?
options:
  - It is not; only rows with her name are deleted
  - Because her pseudonym is in the note, and a pseudonym is still personal data for acme-logistics, which holds the key
  - Because every model input is deleted after an erasure
answer: Because her pseudonym is in the note, and a pseudonym is still personal data for acme-logistics, which holds the key
explanation: >-
  Step 7.3: pseudonymised data is personal data in the hands of someone who holds the additional information.
```

```question
id: why-schedule
prompt: In your own words, why does expired refuse a table that has no rule in the schedule?
answer: >-
  Because a table nobody wrote a rule for is a table nobody decided how long to keep, so it would be kept for ever by
  default. Refusing it makes whoever adds the table write down how long it is kept, what happens then and why, which
  is the record the ICO expects a business to be able to show.
explanation: >-
  A schedule with gaps is a schedule that keeps everything it does not mention.
```

## Hands-on

`main.py` holds `Rule`, `Change` and `Totals`, the loaders, step 7.3's `pseudonym`, `TEST_KEY` and `totals`, which gives the numbers finance has seen. Write three functions, and read `test_main.py` first:

- `keep_until(start, months)` gives the day a row stops being kept, in calendar months.
- `expired(schedule, tables, today)` lists every row whose keeping has ended, with what to do.
- `erase(schedule, tables, person, key)` erases one person's data and returns new tables and every change.

Press **Run tests**. Red at the start is normal; the tests of the given files pass from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/76   # this step's folder: 76 is step 7.4
python main.py
```

It prints the rows due on 20 January and on 20 November 2027, every change that erasing Tom Reed makes, and the totals before and after, which are the same.

## Recap and next

Every table now has a written rule for how long it keeps what, the rows whose time is up are found on any day, and a person's data can be erased without changing a total. **Next:** step 7.5 goes back over Module 7.
