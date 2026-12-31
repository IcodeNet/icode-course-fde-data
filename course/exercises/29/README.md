# Recap: what we learned

Module 2 gives the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) its prices: every amount exact and in one currency, every weight the one a carrier prices by, the rate card as checked data, and the agreed price of each line with the steps that reach it. Module 1 gives typed rows; after this module, each matched line can be priced to the penny and explained. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 2.1 · Money in minor units, with its currency

- **The problem.** A float loses pennies (`float("4.35") * 100` is 434.99999999999994), pounds get added to euros, and a surcharge that is not a whole number of pence rounds differently per line and per invoice.
- **Our approach.** Every amount is whole pence (or cents) with its currency, read with `Decimal`, and adding two currencies is refused. Rounding happens where the rate card says (per line or per invoice) and how (half up or half even), as data, not habit.
- **In production?** Yes. Money is stored as whole minor units or as an exact decimal type in the database, never as a float column, and the rounding rule is part of each customer's or carrier's configuration, tested over many amounts.

### 2.2 · Exchange rates on the right date

- **The problem.** Converting at today's rate makes a past invoice change every time the report runs, and a weekend has no rate of its own.
- **Our approach.** Each line takes the rate published on its invoice date, or the last one before it, never a later one; a rate more than 4 days old is refused as missing; the rate and its day are kept beside the result.
- **In production?** Yes. The rates come from a source finance names, loaded daily with a check for missing working days, and the rule (source, time of day, what a missing day takes) is written down with the auditors.

### 2.3 · Weights and chargeable weight

- **The problem.** Weights arrive in kilograms and tonnes, and a light, bulky pallet takes the space of a heavy one.
- **Our approach.** Every weight becomes exact kilograms, with unknown units refused. The volumetric weight is length × width × height in centimetres, times the pallets, divided by the carrier's divisor in cm³ per kg; the chargeable weight is the larger of the two, rounded up once to a whole kilogram.
- **In production?** Yes, with the divisor and rounding rule read from each carrier's card, and both weights kept, because a dispute about a chargeable weight is a dispute about which measurement is right.

### 2.4 · The rate card as data

- **The problem.** A PDF rate card leaves its bounds to the reader, cannot be checked for gaps and overlaps, and does not say which week's fuel surcharge a Monday delivery takes.
- **Our approach.** Tiers cover weights over their lower bound and up to and including their upper bound, and are checked so that every weight has exactly one price. The fuel surcharge is the one with the latest start on or before the delivery date. Agreed fees are listed by name, and the card has a version.
- **In production?** Yes. The card is agreed with the carrier as a file or in the transport management system, reviewed like code when it changes, and each line is priced by the version in force when it was delivered.

### 2.5 · The agreed price of a line

- **The problem.** Nothing yet says what a line should have cost and why.
- **Our approach.** A line in another currency, and a card whose tiers have a problem, are refused before anything is priced. Each charge has one rule: a delivery by its tier, a fuel surcharge as a share of the agreed delivery price, a fee on the card by its price and quantity, and a fee that is not on the card at nothing. Every step is kept in words, and every difference, over or under, is reported with totals.
- **In production?** Yes. The steps travel with each finding to the person who approves or disputes it, and the findings are scored before release with course 5's quality gate, as the capstone does.

## Check questions

```question
id: recap-float
prompt: Which is the safe way to hold £4.35 in a pipeline?
options:
  - As the float 4.35
  - As 435 whole pence with the currency GBP, read from the text with Decimal
  - As the text "4.35", converted to a float when it is added
answer: As 435 whole pence with the currency GBP, read from the text with Decimal
explanation: >-
  A float holds 4.35 only approximately, and the currency would be lost. Whole pence with their currency are exact and
  cannot be added to euros by mistake.
```

```question
id: recap-rate-date
prompt: An invoice is dated Saturday. Which exchange rate converts it?
options:
  - Monday's, because it is the next one published
  - Friday's, the last rate published on or before the invoice date
  - Today's
answer: Friday's, the last rate published on or before the invoice date
explanation: >-
  A rate published later than the invoice did not exist when it was raised, and today's rate changes the result every
  time the report runs.
```

```question
id: recap-unagreed-fee
prompt: A carrier bills a fee that is not on the rate card. What does the check do?
options:
  - Accepts it at the billed price
  - Prices it at £0.00 and reports the whole amount as a difference, with the step that says it is not on the card
  - Drops the line
answer: Prices it at £0.00 and reports the whole amount as a difference, with the step that says it is not on the card
explanation: >-
  Nothing was agreed, so nothing is owed until someone agrees it. The finding goes to a person with its evidence.
```

```question
id: recap-why-rules-are-data
prompt: In your own words, why are the rounding rule, the exchange-rate rule and the rate card all data rather than code?
answer: >-
  Because each is an agreement with someone outside the code: the carrier, finance or the auditors. As data they can
  be read and checked by those people, changed with a new version when the agreement changes, and applied to past
  lines by the version that was in force, while the code that applies them stays the same.
explanation: >-
  The same idea as Module 1's contracts: the code checks the agreement, and the agreement is written down where both
  sides can see it.
```

## Further reading

- [Python: the decimal module](https://docs.python.org/3/library/decimal.html), including `ROUND_HALF_UP`, `ROUND_HALF_EVEN` and `quantize`
- [Python: floating-point arithmetic, its issues and limitations](https://docs.python.org/3/tutorial/floatingpoint.html), why `float` loses pennies
- [ISO 4217 currency codes and minor units](https://www.six-group.com/en/products-services/financial-information/market-reference-data/data-standards.html), from SIX, the standard's maintenance agency
- [HMRC VAT Notice 700](https://www.gov.uk/guidance/vat-guide-notice-700), paragraph 17.5 on how VAT may be rounded
- [European Central Bank: euro reference exchange rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html), an example of published daily rates
- [Course 1, step 3.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/30/README.md), one test run over many cases, as step 2.1 checks every amount from £0.01 to £10.00

**Next:** Module 3 [removes copies and keeps corrections and credit notes](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/30/README.md) (step 3.1), [writes each reference, postcode and carrier name one way](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/32/README.md) (step 3.2), [joins invoice lines to shipments without multiplying money](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/34/README.md) (step 3.3), and [sends near matches to a person](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/36/README.md) (step 3.4).
