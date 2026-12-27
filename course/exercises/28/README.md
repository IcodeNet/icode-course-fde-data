# The agreed price of a line

## Concept

Steps 2.1 to 2.4 each solve one part of a price: exact money, the right exchange rate, the chargeable weight, and the rate card as data. Nothing yet puts them together and answers the question finance asks of every line: "what should this have cost, and how do you know?" This step does, for Acme Haulage's invoice INV-7201 (`invoice.csv`, nine invented lines), priced by the card from step 2.4 (`rate_card.json`, the same file).

The result for each line is three things: the **agreed price**, every **step** that led to it in words a finance team can check, and the **difference** between what the carrier billed and the agreed price. This is the heart of the [freight invoice and rate-card auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor) the course builds: an overcharge that comes with its explanation is evidence a person can approve or dispute.

## Theory

**One rule per kind of charge.**

- **Delivery:** the price of the tier for the line's chargeable weight (step 2.4's `tier_for`).
- **Fuel surcharge:** the surcharge for the delivery date (step 2.4's `fuel_percent`), as a percentage of the **agreed** delivery price for the same weight, rounded half up to whole pence as the card rounds each line (step 2.1). Never a percentage of what the carrier billed for the delivery: if the delivery is overcharged, a surcharge on the billed price repeats the overcharge, and the check calls it agreed.
- **A fee on the card:** its price times the quantity, such as 2 hours of detention at £60.00.
- **A fee that is not on the card:** nothing, £0.00. Nothing was agreed, so nothing is owed until someone agrees it. Pricing it at what was billed would make every fee the carrier invents look agreed.

**Checked before anything is priced.** Three things stop a line or an invoice before any price is worked out. A line billed in another currency than the card's is refused: subtracting euros from pounds is the mistake steps 2.1 and 2.2 exist to prevent, so the line is converted first, as step 2.2 does. A delivery or a fuel surcharge has a quantity of 1, and any other quantity is refused rather than multiplied. And a card whose tiers have a problem (step 2.4's `tier_problems`) prices nothing at all.

**Every step in words.** Each priced line keeps the steps that led to its price, such as:

```text
the agreed delivery price for 820 kg: £412.50
the fuel surcharge for a delivery on 2026-10-23: 9.5%
9.5% of £412.50 is 3918.75 pence, rounded half up: £39.19
```

A person reading it can check each number against the rate card without running any code. In course 5, [Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals), the capstone's findings are scored; a finding without its steps cannot be checked, so it cannot be trusted.

**The difference.** Billed minus agreed: above zero is an overcharge, below zero an undercharge, and both are reported, because a pipeline that only looks for overcharges is not a check, it is a sales tool. INV-7201 has four differences:

| Line | Charge | Billed | Agreed | Difference | Why |
|---|---|---|---|---|---|
| 3 | delivery, 500 kg | £295.00 | £240.00 | £55.00 | 500 kg is in the tier up to 500 kg |
| 4 | fuel surcharge, 500 kg | £29.50 | £22.80 | £6.70 | the carrier took 10.0%, the next week's surcharge, of its own £295.00; 9.5% of the agreed £240.00 is agreed |
| 7 | pallet wrap | £12.00 | £0.00 | £12.00 | not on the card |
| 8 | detention, 2 hours | £150.00 | £120.00 | £30.00 | £60.00 an hour is agreed |

Billed £1,943.19, agreed £1,839.49, so £103.70 above the rate card, on 4 of 9 lines. Each difference names what to dispute, and the steps are the evidence.

**What is still open.** The lines here are already matched to their consignments and carry their chargeable weights. Module 3 removes copies and joins invoice lines to shipments on messy references, and Module 5 checks detention against the delivery events that prove a driver waited.

## Check questions

```question
id: fee-not-on-card
prompt: A line bills £12.00 for pallet wrap, and pallet wrap is not on the rate card. What is its agreed price?
options:
  - £12.00, because that is what was billed
  - £0.00, because nothing was agreed for it, so the whole £12.00 is a difference to raise
  - It cannot be priced, so it is left out
answer: £0.00, because nothing was agreed for it, so the whole £12.00 is a difference to raise
explanation: >-
  Pricing an unagreed fee at what was billed makes every new fee look agreed. Leaving the line out hides it.
```

```question
id: surcharge-base
prompt: The carrier billed a 500 kg delivery at £295.00; the card's price for 500 kg is £240.00. The fuel surcharge is 9.5%. What is the agreed surcharge?
options:
  - £28.03, 9.5% of £295.00
  - £22.80, 9.5% of the agreed £240.00
  - Whatever the carrier billed
answer: £22.80, 9.5% of the agreed £240.00
explanation: >-
  A surcharge on the billed price repeats the delivery's overcharge. The agreed price of each line rests only on the
  rate card.
```

```question
id: undercharge
prompt: A line is billed £8.00 below its agreed price. Should the check report it?
options:
  - No, because acme-logistics pays less
  - Yes, because the check reports every difference from the rate card, in both directions
  - Only if it is more than £10
answer: Yes, because the check reports every difference from the rate card, in both directions
explanation: >-
  An undercharge may be a mistake the carrier will correct on the next invoice, or a sign that the card used is the
  wrong version. A check that only finds money for one side is not evidence.
```

```question
id: why-steps
prompt: In your own words, why does each priced line keep the steps that led to its price?
answer: >-
  Because the difference is only useful if a person can check it. The steps say which tier, which week's surcharge and
  which fee price were used, so finance can confirm the finding against the rate card and send it to the carrier as
  evidence, without reading any code.
explanation: >-
  An unexplained number gets argued about; an explained one gets approved or disputed.
```

## Hands-on

`main.py` holds the `Money`, `Tier`, `Fuel`, `RateCard`, `Line`, `Priced` and `Check` models, the loaders, `to_money` (as strict as step 2.1's), `half_up`, and step 2.4's `bound`, `tier_problems`, `tier_for` and `fuel_percent`. Write two functions, and read `test_main.py` first:

- `agreed_price(line, card)` refuses a line in another currency, and returns the agreed price of one line, with every step, and the difference from what was billed.
- `check_invoice(lines, card)` refuses a card with tier problems, prices every line, keeps the lines with a difference, and adds up the billed, agreed and difference totals.

Press **Run tests**. Red at the start is normal; the tests of the given `to_money` pass from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/28   # this step's folder: 28 is step 2.5
python main.py
```

It prices every line of INV-7201 with its steps, and prints the totals.

## Recap and next

Every line of an invoice now has the price the rate card agreed, the steps that reach it, and the difference from what was billed. **Next:** the recap of Module 2.
