# Recap: what we learned

Module 3 gives the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) its matched lines: every line once, every correction applied by a written rule, every key written one way beside the way it arrived, every line joined to its shipment or kept as unmatched, and every near match decided safely or sent to a person. Module 2 can price a line once it is matched; after this module, October's 26 landed rows are 13 lines, 11 of them matched to a shipment and 2 in a review queue. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 3.1 · Copies and corrections

- **The problem.** Files with new bytes can repeat lines already landed, a later file can change a line on purpose, and a credit note looks like a copy of the line it credits. Adding up every row pays some lines twice; keeping the latest row lets an old copy undo a correction.
- **Our approach.** A copy repeats an earlier row's key and content, with the amount compared as exact pence and with its currency; Polars' `is_first_distinct` on a struct of those columns finds them in landing order. A row from a later version of the same file corrects the line. Any other disagreement holds the line for a person. A credit note has its own key and is kept as a line with its negative amount. Totals are kept per currency.
- **In production?** Yes. The rule is written in each carrier's contract, the copies and corrections are kept as evidence beside the lines, and held lines go to the same queue as step 3.4's near matches.

### 3.2 · Keys written many ways

- **The problem.** One shipment, ACM-104232, is written `ACM-104232`, `acm 104232` and `104232`; postcodes and carrier names vary as much. A join on the text as written matches only `ACM-104232` and misses the other two spellings, and a rule that repairs typing mistakes matches the wrong shipment.
- **Our approach.** Rules remove only differences that do not matter (case, spaces, separators, a legal-form word) and give no key to a value that does not fit. The key sits beside the value as written. Every variant seen has a test with its expected key.
- **In production?** Yes. The variants come from the real files, each new one is added to the tests before the rule changes, and the list of known carriers is reference data that a person owns.

### 3.3 · Joins that do not multiply money

- **The problem.** A join to a table with two rows for one key counts a line's money twice, and an inner join drops a line that matches nothing. Neither raises an error.
- **Our approach.** Count the rows per key on each side first, and refuse anything but one to one or many to one, naming the repeated keys. Keep unmatched lines with an anti join. Check that matched and unmatched hold the same rows and pence per currency as the lines before. Keep the lines' order with `maintain_order`.
- **In production?** Yes. Every join in a money pipeline states its relationship, and the before-and-after totals are logged on every run. In dbt, Module 4 writes the same checks as tests.

### 3.4 · Near matches, with a person to decide

- **The problem.** Two lines, £845.00, match no shipment. A rule must not guess, and leaving them unchecked is not an answer either.
- **Our approach.** RapidFuzz's `fuzz.ratio` scores each unmatched reference against every real one. A threshold says which are candidates, a money limit sends every large line to a person, and a tie is never settled by order. The rest go to a review queue, a table with a reason on every row.
- **In production?** Yes, with the threshold and the limit agreed with finance and measured against decisions people have made, each decision stored with who made it, and a queue that someone owns and empties.

## Check questions

```question
id: recap-copy
prompt: A re-sent file writes INV-7002 line 1 as 1204.50 GBP; the first file wrote 1,204.50 GBP, with the same reference and charge. What is the re-sent row?
options:
  - A correction, because the text is different
  - A copy, because its key and content are the same once the amount is read as exact pence
  - A new line
answer: A copy, because its key and content are the same once the amount is read as exact pence
explanation: >-
  Content is compared as values, not as text: 120,450 pence in pounds both times.
```

```question
id: recap-normalise
prompt: Which change may a rule for consignment references make?
options:
  - Turn the letter O into a zero
  - Remove spaces and hyphens and write the letters in capitals
  - Add a missing digit
answer: Remove spaces and hyphens and write the letters in capitals
explanation: >-
  A rule removes differences that do not change which shipment is named. Anything else is a guess, and a near match
  goes to a person.
```

```question
id: recap-join
prompt: Before joining invoice lines to an export, you find that one consignment has two rows in it. What do you do?
options:
  - Join anyway and divide the total by two
  - Refuse the join and name the repeated key, because the line's money would be counted twice; find or build a table with one row per consignment
  - Use an inner join, which removes copies
answer: Refuse the join and name the repeated key, because the line's money would be counted twice; find or build a table with one row per consignment
explanation: >-
  The export answers another question, at another grain. The join is refused, and the person who owns the data is
  told which key repeats.
```

```question
id: recap-person
prompt: In your own words, which decisions in this module does the pipeline make itself, and which does it leave to a person?
answer: >-
  It decides what its written rules cover: copies, corrections from a later version of the same file, keys for values
  that fit, joins whose relationship is safe, and near matches with one clear best candidate on a small line. It
  leaves to a person any other disagreement between rows, every large near match and every tie, with the evidence
  for each.
explanation: >-
  A pipeline earns trust by being exact where it has a rule, and by asking where it has none.
```

## Further reading

- [Polars: `Expr.is_first_distinct`](https://docs.polars.io/api/python/stable/reference/expressions/api/polars.Expr.is_first_distinct.html), the first row of each distinct value, as step 3.1 uses it
- [Polars: `DataFrame.join`](https://docs.polars.io/api/python/stable/reference/dataframe/api/polars.DataFrame.join.html), its join strategies, `validate`, `nulls_equal` and `maintain_order`
- [Office for National Statistics: postal geography](https://www.ons.gov.uk/methodology/geography/ukgeographies/postalgeography), the outward and inward parts of a UK postcode
- [Python: regular expression syntax](https://docs.python.org/3/library/re.html#regular-expression-syntax), including what `\d` matches in text
- [RapidFuzz 4.0.1 on PyPI](https://pypi.org/project/rapidfuzz/4.0.1/), the library behind `fuzz.ratio` and `process.extract`, the score and the search step 3.4 uses; `help(fuzz.ratio)` and `help(process.extract)` in the course's Python show their docstrings

**Next:** Module 4 does the same work in SQL with DuckDB, in dbt and in PySpark, and says when each is the right tool. It is [coming soon](https://github.com/IcodeNet/icode-course-fde-data/blob/main/docs/course-plan.md).
