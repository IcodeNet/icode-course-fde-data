# Read with an explicit schema

## Concept

Step 1.1 lands every file once, and knows which version to read. It still has not read a single value. This step reads one: Acme Northern Freight's October invoice file, `northern-2026-10.csv`. Open it in a text editor and every value is plain: invoice number `0007012`, account `000731`, service `NA` (the carrier's code for next day, morning), weight `820`, amount `412.50`.

Now let a library read it with its defaults:

| Column | In the file | Polars, guessing | pandas, guessing |
|---|---|---|---|
| `invoice_no` | `0007012` | `7012` | `7012` |
| `account_no` | `000731` | `731` | `731` |
| `service` | `NA` | `NA` | missing (`NaN`) |
| `weight_kg` | `1.5e3` (scientific notation: 1.5 × 1,000) | `1500.0` | `1500.0` |
| `weight_kg` | (empty) | missing (`null`) | missing (`NaN`) |

(`null` and `NaN` are how Polars and pandas mark a missing value.) No error, no warning. Invoice 0007012 is now 7012, and will never match the carrier's own records; every next-day-morning delivery has lost its service code in pandas; and a weight written `1.5e3`, which no carrier's system writes on purpose, is accepted as 1,500 kg. This step reads every column as text, so nothing is guessed, and then turns each value into its kind by the contract, keeping every value that does not fit with the reason.

## Theory

**Type inference guesses.** Reading a CSV, Polars and pandas look at the values in each column and pick a type: whole numbers, decimal numbers, text. That is a guess about the data, made by a library that has never seen the contract. Digits that are an identifier, such as an invoice number, an account number or a numeric postcode in many countries, become numbers, and a number has no leading zeros. pandas also has a list of words that it reads as missing: `NA`, `N/A`, `null`, `NULL`, `None`, `nan` and more ([`read_csv`'s `na_values`](https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html)). A service code, a country code (`NA` is Namibia) or a person's initials can be on that list.

**Read everything as text first.** Both libraries can be told not to guess:

- Polars: `pl.read_csv(path, infer_schema=False, null_values=[""])` reads every column as `String` ([`read_csv`](https://docs.polars.io/api/python/stable/reference/api/polars.read_csv.html)). `null_values=[""]` makes an empty field and a quoted empty field (`""`, which many exporters write for every empty value) missing (`null`): a quoted `""` is still text to Polars unless you say it is missing. `NA` is the text `NA`, and a field of spaces keeps its spaces.
- pandas: `pd.read_csv(path, dtype=str, keep_default_na=False, na_values=[""], skip_blank_lines=False)` reads every column as `str`, switches off the list of missing words, and keeps only an empty field, quoted or not, as missing. pandas skips a blank line by default, and Polars reads it as a row of missing values; `skip_blank_lines=False` keeps it in pandas too, so both readers count the same rows and a row number points at the same line.

Every value is then exactly what the file says. The table in the Concept is checked by this repository's own tests, against the pinned versions of both libraries, so a new version that guesses differently shows.

**Then cast by the contract, and keep every failure.** A **schema** is the shape the contract promises: each column's kind. The contract, not the library, says that `invoice_no` is text, `line_no` a whole number, `delivered_on` a date and `amount` money. **Casting** turns each value's text into its kind. A value that does not fit is not a small problem to tidy away. It is a finding for the source's owner, so each one is kept with its row, its column, the value as written, and the reason:

| Kind | Fits | Does not fit, and why |
|---|---|---|
| count | `1`, `12` | `1a`, ` 1` (a space), `-1`: not a whole number; more than 9,223,372,036,854,775,807, the largest whole number a 64-bit column holds: too large for a whole number |
| money | `412.50`, `1,204.50`, `-3.10` | `12O.00` (a letter O), `41.255` (three decimal places): not an amount with two decimal places; more than 10 digits before the point: too large for an amount |
| weight | `820`, `1.5` | `1.5e3`: not a weight written in digits; more than 9 digits before the point: too large for a weight |
| date | `2026-10-31` | `31/10/2026`: not a date written YYYY-MM-DD; `2026-09-31`: not a real date |

The given `parse` does this for one value. It is strict on purpose: the whole text must fit, and nothing is rounded or guessed. The size limits come from the typed table that `typed_frame` builds: money is `Decimal(12, 2)`, 12 digits in all with 2 after the point, and a weight `Decimal(12, 3)`, with 3 after it. A value too large for its column is a failure with its reason, never a crash when the table is built. Polars' own cast to a decimal type is not strict in this way: it rounds `41.255` to `41.26` and reads `1e3` as `1000.00` without a word (also checked by this repository's tests). Module 2 reads money properly, in whole pence with its currency.

**A failure is not a missing value.** An empty field is missing, and whether a field may be empty is a rule of the contract, which step 1.3 checks. A value that is there and does not fit is a failure of its kind. If a failed cast simply became empty, `12O.00` would look like a line with no amount, and nobody would ever ask the carrier about it. So a failed value becomes `None` in the row **and** a failure with its reason.

**Rows are counted the way a person counts them**, from 1, below the header, so a failure can be found in the file by its row number.

## Check questions

```question
id: why-zeros-vanish
prompt: Polars reads invoice number 0007012 as 7012 by default. Why?
options:
  - Because the file is broken
  - Because Polars guesses each column's type from its values, sees only digits, and reads them as a number, which has no leading zeros
  - Because invoice numbers are always numbers
answer: Because Polars guesses each column's type from its values, sees only digits, and reads them as a number, which has no leading zeros
explanation: >-
  The file is right; the guess is wrong. An invoice number is an identifier made of digits, and only the contract can
  say so. infer_schema=False reads it as text.
```

```question
id: na-in-pandas
prompt: Acme Northern Freight's service code NA means next day, morning. What does pd.read_csv do with it by default?
options:
  - Keeps it as the text "NA"
  - Reads it as a missing value, because NA is on pandas' list of words that mean missing
  - Raises an error
answer: Reads it as a missing value, because NA is on pandas' list of words that mean missing
explanation: >-
  keep_default_na=False switches that list off, and na_values=[""] keeps an empty field as the only missing value.
  Polars has no such list by default, so the two libraries disagree unless you tell both what you mean.
```

```question
id: failure-not-null
prompt: The amount 12O.00 has a letter O for a zero. What should the cast do with it?
options:
  - Read it as 120.00, because that is obviously what the carrier meant
  - Leave the amount empty and move on
  - Leave the amount empty in the row, and record a failure with the row, the column, the value as written and the reason
answer: Leave the amount empty in the row, and record a failure with the row, the column, the value as written and the reason
explanation: >-
  Guessing can be wrong, and silence hides it. The failure is a finding the carrier can act on; step 1.3 sends the row
  to a quarantine table with it.
```

```question
id: empty-or-failure
prompt: In your own words, why is an empty weight not a cast failure in this step, while a weight of 1.5e3 is?
answer: >-
  An empty weight is missing: the value is not there. Whether the weight may be missing is the contract's rule, and
  step 1.3 checks it. 1.5e3 is there, and does not fit the kind the contract promises, so it is a failure with a
  reason the carrier can fix.
explanation: >-
  Keeping the two apart tells the source's owner two different things: a field they did not fill in, and a value
  they wrote in the wrong form.
```

## Hands-on

`main.py` holds the `Field`, `CastFailure` and `Cast` models, the contract's fields for this file (`NORTHERN`), `parse`, which casts one value or raises `ValueError` with the reason, and `typed_frame`, which turns your cast rows into a Polars table with a type per column. Write three functions, and read `test_main.py` first:

- `read_text_polars(path)` reads every column as text with Polars, guessing nothing.
- `read_text_pandas(path)` does the same with pandas, keeping `NA` as text and only an empty field as missing.
- `cast_by_contract(frame, fields)` casts each row's values with `parse`, in the order of the fields, and keeps every failure.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/12   # this step's folder: 12 is step 1.2
python main.py
```

It shows what each library guesses, then the file read as text and cast by the contract, then the five values that do not fit.

## Recap and next

Every value is now read as written and turned into its kind by the contract, with every failure kept. **Next:** step 1.3 turns the rest of the contract into checks on every row, and sends the rows that break one to a quarantine table instead of dropping them.
