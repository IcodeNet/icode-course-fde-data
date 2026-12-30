# Money in minor units, with its currency

## Concept

Module 1 gives typed rows: every amount is read without guessing, and a value that does not fit is quarantined. It does not yet say what an amount **is**. Step 0.2 shows the first problem: the spreadsheet added €697.60 to the pounds as if they were pounds. The second problem is smaller and more common. Acme Haulage's invoice INV-7101 (`invoice.json`) has four deliveries in the week of 12 October, at the prices of the rate card that step 2.4 turns into data, and a fuel surcharge of 9.5% on each. 9.5% of £412.50 is £39.1875: not a whole number of pence.

| Delivery | Fuel surcharge at 9.5%, exactly |
|---|---|
| £412.50 | 3,918.75 pence |
| £388.00 | 3,686 pence |
| £1,104.50 | 10,492.75 pence |
| £295.00 | 2,802.5 pence |

Round each line to whole pence, half up, and add them, and the surcharge is £209.01. Add the exact lines and round once, and it is £209.00. Both are "right"; only one is what the rate card agreed. A penny on one invoice is nothing; a penny on every one of tens of thousands of invoices is a finding that a finance team has to explain. This step keeps every amount exact, with its currency, and rounds exactly where and how the rate card says.

## Theory

**Whole pence, with the currency.** An amount is stored as a whole number of its currency's smallest unit, its **minor unit**: pence for pounds, cents for euros. The minor unit belongs to each currency, and [ISO 4217](https://www.six-group.com/en/products-services/financial-information/market-reference-data/data-standards.html) (the international standard for currency codes such as GBP and EUR; SIX, its maintenance agency, publishes the list) records it: pounds and euros have 2 decimal places, so £412.50 is 41,250 pence, but the Japanese yen (JPY) has 0 and the Kuwaiti dinar (KWD) 3. This course uses only GBP and EUR, so `* 100` is right here; a system with more currencies looks up each one's minor unit. The currency travels with the number in one `Money` value, so pounds and euros can never be added by accident: `add` refuses, with "cannot add GBP to EUR". Step 2.2 converts euros to pounds first, at the rate of the right date.

**Read with `Decimal`, never `float`.** A `float` is a binary fraction, and most decimal amounts have no exact binary form: `float("4.35") * 100` is `434.99999999999994`, and `int()` of that is 434 pence, a penny short. Python's [`decimal`](https://docs.python.org/3/library/decimal.html) module keeps decimal numbers exact: `Decimal("4.35") * 100` is exactly 435. `to_money` reads text such as `1,204.50` with `Decimal`, and refuses text with more than two decimal places, because choosing which penny is meant is rounding nobody agreed. The tests check every amount from £0.01 to £10.00, the way [course 1, step 3.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/30/README.md) runs one test over many cases.

**Where the rounding happens.** A rate card says where amounts that are not whole pence are rounded:

- **per line:** each line is rounded to whole pence, then the lines are added;
- **per invoice:** the exact lines are added, and the total is rounded once.

The two can differ by a penny or more on one invoice, as the table above shows. The rule is part of the agreement, so it is a field of the invoice's data (`"rounding": "per invoice"`), not a habit of the code.

**How the rounding happens.** Two rules, which differ only for an exact half:

| Rule | 2.5 | 3.5 | -2.5 | When it is right |
|---|---|---|---|---|
| half up | 3 | 4 | -3 | when an agreement or a regulator says "to the nearest penny": a half goes away from zero. The EU's rule for converting to the euro, for example, rounds a half up ([Regulation 1103/97, Article 5](https://eur-lex.europa.eu/legal-content/EN/ALL/?uri=CELEX:31997R1103)) |
| half even | 2 | 4 | -2 | when many amounts are rounded and then added, and an upward drift would show: a half goes to the even neighbour, so halves go up and down equally often. It is also called **banker's rounding**, and it is what [Python's built-in `round`](https://docs.python.org/3/builtins/functions.html#round) does |

Python's `decimal` module calls them `ROUND_HALF_UP` and `ROUND_HALF_EVEN`, and `quantize(Decimal(1), rounding=...)` rounds a `Decimal` to a whole number by the rule given. Because `round` uses half even, `round(2.5)` is 2, which surprises people who expect 3. Anything that is not a half goes to the nearer penny under both rules. The rate card says which rule applies, and the code reads it from the data.

**Exact, up to 28 digits.** `Decimal` keeps 28 significant digits by default ([the decimal context](https://docs.python.org/3/library/decimal.html#context-objects)), far more than any invoice needs: a value with more digits than that is rounded before your rule sees it. A system that handles such values raises the precision with `decimal.localcontext`.

**VAT, rounded by HMRC's rules.** VAT (value added tax, the UK's sales tax) is a percentage of a net amount, so it has the same two places to round: on each line, or on the invoice's total. How it rounds is not the carrier's choice: HMRC (the UK's tax authority) sets it in [VAT Notice 700, paragraph 17.5](https://www.gov.uk/guidance/vat-guide-notice-700). VAT worked out on each line may be rounded to the nearest penny or down to a tenth of a penny, consistently; VAT on an invoice's total may be rounded down to a whole penny. The given `vat_on_line` uses one of those options, the nearest penny on each line, a half up; it is a simplification, and a real system uses the option the business has chosen.

**What the step does not do.** It does not say which surcharge percentage is right; step 2.4 turns the rate card into data, and step 2.5 prices each line by it.

## Check questions

```question
id: why-not-float
prompt: Why does the course read amounts with Decimal rather than float?
options:
  - Because Decimal is faster
  - Because a float holds most decimal amounts only approximately, so float("4.35") * 100 is 434.99999999999994 and a penny goes missing
  - Because float cannot hold negative amounts
answer: Because a float holds most decimal amounts only approximately, so float("4.35") * 100 is 434.99999999999994 and a penny goes missing
explanation: >-
  Decimal keeps decimal numbers exact. Money is then stored as whole pence, an int, which is exact too.
```

```question
id: where-to-round
prompt: Three lines of exactly 0.5 pence each. The rate card rounds per invoice, half up. What is the total?
options:
  - 3 pence, because each line rounds up to 1
  - 2 pence, because the exact total is 1.5 pence and it rounds once, half up, to 2
  - 1 penny
answer: 2 pence, because the exact total is 1.5 pence and it rounds once, half up, to 2
explanation: >-
  Rounding per line would give 3 pence. Where the rounding happens is part of the agreement, and a penny's
  difference on every invoice adds up.
```

```question
id: half-even
prompt: Which rule rounds 2.5 pence to 2 pence?
options:
  - half up
  - half even
  - both
answer: half even
explanation: >-
  Half even sends a half to the even neighbour: 2.5 to 2, 3.5 to 4. Half up sends it away from zero: 2.5 to 3. Both
  send 2.4 to 2 and 2.6 to 3.
```

```question
id: why-the-currency-travels
prompt: In your own words, why does every amount carry its currency, instead of the pipeline knowing that "amounts are in pounds"?
answer: >-
  Because a source can send another currency without warning, as Acme Haulage's euro lines in step 0.2 show. When the
  currency is part of the value, adding pounds to euros fails at once with a clear error, instead of producing a total
  that looks right and is not.
explanation: >-
  The contract in step 0.1 names each money field's currency; the Money value carries it through every step after
  the file is read.
```

## Hands-on

`main.py` holds the `Money` model (whole pence and the currency, printed as a person reads it), the `Invoice` model, `load_invoice`, `surcharge`, which gives a percentage of a delivery in exact pence, and `vat_on_line`. Write four functions, and read `test_main.py` first:

- `to_money(amount, currency)` reads an amount written as text in whole pence, exactly, and refuses text that is not one.
- `add(a, b)` adds two amounts in one currency, and refuses two currencies.
- `round_minor(exact, rule)` rounds exact pence to whole pence, half up or half even.
- `invoice_total(exact_lines, currency, rounding, rule)` adds lines given as exact pence, rounding per line or per invoice.

Press **Run tests**. Red at the start is normal; one test of the given `Money` passes from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/20   # this step's folder: 20 is step 2.1
python main.py
```

It prints the invoice's fuel surcharge rounded both ways, the VAT on one line, and what happens when pounds meet euros.

## Recap and next

Every amount is now whole pence with its currency, read exactly, and rounded where and how the rate card says. **Next:** step 2.2 converts Acme Euro Transport's euro lines to pounds, at the rate of the right date.
