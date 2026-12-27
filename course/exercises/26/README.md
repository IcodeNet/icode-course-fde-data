# The rate card as data

## Concept

Steps 2.1 to 2.3 give exact money in one currency and a chargeable weight for every consignment. The prices they are compared with still live in a PDF: Acme Haulage's rate card, which finance reads by eye. A PDF cannot answer the questions an audit asks of every line. Which price does a consignment of exactly 500 kg take, when one tier says "250 to 500 kg" and the next "500 to 1,000 kg"? Which week's fuel surcharge applies to a delivery on a Monday? Is "pallet wrap" an agreed fee at all?

This step turns the rate card into a file both sides agree, `rate_card.json`, and checks it before anything is priced with it. Every price on it is invented.

## Theory

**Tiers with exact bounds.** A weight tier says which chargeable weights it prices, and the card says precisely what its bounds mean. Acme Haulage's card says a tier covers weights **over** its lower bound and **up to and including** its upper bound:

| Tier | Covers | Price |
|---|---|---|
| 1 | over 0 kg up to 250 kg | £140.00 |
| 2 | over 250 kg up to 500 kg | £240.00 |
| 3 | over 500 kg up to 650 kg | £295.00 |
| 4 | over 650 kg up to 800 kg | £388.00 |
| 5 | over 800 kg up to 850 kg | £412.50 |
| 6 | over 850 kg up to 1,000 kg | £455.00 |
| 7 | over 1,000 kg up to 2,000 kg | £820.00 |
| 8 | over 2,000 kg up to 2,500 kg | £1,104.50 |
| 9 | over 2,500 kg | £1,450.00 |

So 500 kg is in tier 2, and 501 kg in tier 3. "250 to 500 kg" written on a PDF leaves the bound to whoever reads it; the data leaves nothing to read. Chargeable weights are whole kilograms (step 2.3), so every weight has exactly one tier. The tiers are uneven because they are the ones Acme Haulage and acme-logistics agreed, and they are the card behind every October invoice in the course: step 0.2's £412.50 for 820 kg, £388.00 for 760 kg and £295.00 for 610 kg are all on it.

**A check before the card is used.** A rate card is typed by a person, and a person can leave a gap (tier 1 ends at 250 kg and tier 2 starts over 300 kg: what does 275 kg cost?) or an overlap (tier 2 starts over 200 kg: 225 kg has two prices). `tier_problems` checks, in the order the card lists the tiers:

- the first tier starts over 0 kg;
- each tier's upper bound is above its lower bound;
- each tier starts exactly where the one before it ends, with no gap and no overlap;
- only the last tier has no upper bound, and the last one has none.

A card with a problem is not used to price anything: `python main.py` prints the problems and stops, and step 2.5 refuses such a card before it prices a line. The problem goes back to whoever agreed the card, as a contract problem does in step 0.1.

**A fuel surcharge that changes by date.** Diesel prices move, so the card's fuel surcharge is a list of percentages, each from a Monday until the next change. A delivery takes the surcharge with the latest start on or before its delivery date. A delivery on the Monday a new surcharge starts takes the new one; a delivery on the Friday before takes the old one:

| Delivered on | Surcharge |
|---|---|
| Friday 23 October | 9.5%, from 12 October |
| Monday 26 October | 10.0%, from 26 October |
| Sunday 1 November | 10.0%, from 26 October |
| Monday 2 November | 9.5%, from 2 November |

The date that decides is the **delivery** date, because that is when the fuel was burned, and the card says so. Taking the invoice date, or "the latest surcharge", charges one week's fuel at another week's price.

**Agreed fees, by name.** Extra fees (a tail lift, a platform on the back of the lorry that lowers goods to the ground; a two-person delivery; detention while a driver waits) are listed by name with their price. A fee that is not on the list was never agreed, and step 2.5 prices it at nothing.

**A version.** The card has a version, `2026-10`, as a contract does in step 1.4. When the prices change, a new version is agreed, and each line is priced by the version in force when it was delivered.

## Check questions

```question
id: bound
prompt: Tier 2 covers over 250 kg up to 500 kg, and tier 3 over 500 kg up to 1,000 kg. Which tier prices exactly 500 kg?
options:
  - Tier 2, because it covers up to and including 500 kg
  - Tier 3, because it starts at 500 kg
  - Both, so the cheaper one
answer: Tier 2, because it covers up to and including 500 kg
explanation: >-
  Tier 3 covers weights over 500 kg. The bounds are part of the agreement, and the data states them so that nobody has
  to read them off a PDF.
```

```question
id: gap
prompt: Tier 1 is over 0 kg up to 250 kg, and tier 2 over 300 kg up to 500 kg. What is wrong?
options:
  - Nothing
  - The tiers overlap
  - They leave a gap, so no weight over 250 kg up to 300 kg has a price
answer: They leave a gap, so no weight over 250 kg up to 300 kg has a price
explanation: >-
  A gap leaves weights unpriced; an overlap gives some weights two prices. Either one goes back to the people who
  agreed the card before it prices anything.
```

```question
id: monday-surcharge
prompt: A new surcharge of 10.0% starts on Monday 26 October; the one before was 9.5%. Which applies to a delivery on Monday 26 October?
options:
  - 9.5%, because the new one starts after that day
  - 10.0%, because a surcharge applies from its start day, so a delivery on that Monday takes the new one
  - Whichever is on the invoice
answer: 10.0%, because a surcharge applies from its start day, so a delivery on that Monday takes the new one
explanation: >-
  The surcharge with the latest start on or before the delivery date applies. Comparing with "before" instead of "on
  or before" takes the wrong week's surcharge every Monday.
```

```question
id: why-data
prompt: In your own words, why does the rate card become a data file both sides agree, instead of staying a PDF that finance reads?
answer: >-
  Because a program can only check thousands of lines against prices it can read exactly. As data, every bound, date
  and fee is stated without interpretation, it can be checked for gaps and overlaps before use, it has a version, and
  both the carrier and acme-logistics can see the same prices the audit uses.
explanation: >-
  It is a data contract for prices, the same idea as step 0.1's contracts for files.
```

## Hands-on

`main.py` holds the `Tier`, `Fuel` and `RateCard` models, `load_card` and `bound`, which writes a tier's bounds as a person reads them. Write three functions, and read `test_main.py` first:

- `tier_problems(tiers)` returns what stops the tiers from pricing every weight exactly once, one line per problem, in a fixed order.
- `tier_for(card, kg)` returns the tier that prices a chargeable weight.
- `fuel_percent(card, delivered_on)` returns the fuel surcharge for a delivery date.

Press **Run tests**. Red at the start is normal; the two tests of the given card and `bound` pass from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/26   # this step's folder: 26 is step 2.4
python main.py
```

It checks the card's tiers, prices five weights including three on a bound, and gives the surcharge for three delivery dates.

## Recap and next

The rate card is now data: tiers with exact bounds that are checked before use, a fuel surcharge by delivery date, and a list of agreed fees. **Next:** step 2.5 prices each line of an invoice by it, step by step, and finds what the carrier billed above it.
