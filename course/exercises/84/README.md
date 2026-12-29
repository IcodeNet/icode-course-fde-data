# Every difference, to the penny

## Concept

Step 8.4 gives 25 lines matched to their shipments and one that matches nothing. Now the question finance asked in the brief: which charges are wrong, and by exactly how much? November hides six kinds of mistake among the 26 lines, each one a lesson from Modules 2 and 5:

- a delivery billed in the tier above its weight (ACM-200103: 2.4 tonnes billed as over 2,500 kg);
- a fuel surcharge worked out on the wrong delivery price, and one at a rate that no longer applied on its delivery date;
- a fuel surcharge rounded half up by a carrier whose card rounds half even: one penny;
- detention billed for longer than the driver waited, by the delivery events;
- a fee that is not on the card, billed by two carriers and paid by acme-logistics last month;
- a reference that matches no consignment.

This step prices every line by its carrier's card, says why in words finance can check, and finds every one of them, to the penny.

## Theory

**Three cards, three sets of rules.** `rate_cards.json` holds a card per carrier: its currency, its weight tiers, its fuel surcharges by date, its agreed fees, its detention terms, the divisor for volumetric weight and its own rounding rule. Acme Euro Transport's card is in euros, so its lines are priced in euros, and no euro is ever added to a pound (step 2.1).

**The price of a delivery (steps 2.3 and 2.4).** The chargeable weight is the larger of the actual weight and the volumetric weight: the consignment's length × width × height in centimetres, divided by the card's divisor, in whole kilograms rounded up. ACM-200102 weighs 610 kg but fills 240 × 120 × 180 cm, which at Acme Haulage's divisor of 5,000 is 1,037 kg, so it is priced in the tier over 1,000 kg. A tier covers weights over its lower bound and up to and including its upper bound, so 500 kg is in "over 250 kg up to 500 kg".

**The fuel surcharge (steps 2.4 and 2.5).** The surcharge is a percentage of the agreed delivery price for the same weight, never of what was billed: a carrier that overbills the delivery overbills the surcharge with it, and the auditor finds both. The percentage is the one in force on the delivery date; Acme Haulage's drops from 9.5% to 9.0% on 16 November.

**The card's own rounding (step 2.1).** 8.5% of £365.00 is 3,102.5 pence. Acme Haulage's card rounds half up, which gives £31.03. Acme Northern Freight's card rounds half even, which takes a half to the nearest even penny: £31.02. Acme Northern Freight billed £31.03, so the line is overcharged by £0.01. A penny is small, but the brief asks for every overcharge to the penny, and a rule applied wrongly on every line of every invoice is not small. Python's [`decimal` module](https://docs.python.org/3/library/decimal.html#decimal.ROUND_HALF_EVEN) names both rules.

**Detention from the events (step 5.5).** A visit is an arrival and the departure that follows it at the delivery address. Handsets write the consignment's reference many ways (`acm 200101`, `200101`), so each event's reference is normalised by step 3.2's rules before it is compared with the shipment's key; compared as written, the visit is never found, and a backed wait turns into a dispute once the month closes. The card gives free minutes per visit; detention is agreed only for the minutes beyond them, added over the visits, at the card's price an hour, by the minute, and never for more than the hours billed. ACM-200104's driver waited 150 minutes; the first 60 are free, so 90 minutes at £60.00 an hour is £90.00, and the carrier billed £120.00. When the departure has not arrived yet, the wait is not proven. While the month can still receive late events (its end has not reached the watermark, step 5.3), the line is **waiting for evidence**, not disputed: ACM-200203's departure reaches acme-logistics nearly five days late, and on 24 November the same line is agreed. Once the month is complete, a wait with no departure is agreed at nothing.

**A fee nobody agreed.** A charge that is not on the card was never agreed, so its agreed price is nothing, and the whole amount is an overcharge. `history.json` shows that acme-logistics paid "pallet exchange" to both carriers in October, before the auditor existed. That is evidence a person should see, so `audit` adds it to the finding, and it changes nothing else: paying a charge before does not make it agreed. An auditor that approved a charge because it matched last month's bill would approve every mistake for ever after the first one was paid. The brief makes this a gate of zero: `out_of_contract_approved`.

**Refused, not converted.** A line billed in another currency than its carrier's card, such as euros on a card in pounds, is refused before it is priced, as step 7.2 refuses one: "billed in EUR, which Acme Haulage's contract does not allow". Converting it to fit would agree a price nobody agreed. The same holds for a line that matches no shipment, and for a line the card cannot price at all, such as a delivery billed with a quantity of 2 or a fuel surcharge before the card's first fuel day: each is refused with the reason, so one odd row never stops the month's audit.

**A finding finance can check.** Each line gets one finding: its status (agreed, overcharged, undercharged, waiting for evidence, unmatched, or refused), what was billed, what was agreed, the difference, the card that priced it, and the evidence, one step at a time, such as "9.5% of £1,104.50 is 10492.75 pence, rounded half up: £104.93". Step 8.6 builds the report for finance from these, and step 8.7 drafts the disputes.

## Check questions

```question
id: fuel-on-billed
prompt: Acme Haulage bills ACM-200103's delivery at £1,450.00 instead of £1,104.50, and its fuel surcharge at 9.5% of £1,450.00. Why does the auditor work the surcharge out on £1,104.50?
options:
  - Because the surcharge is a share of the agreed delivery price, so the overbilled delivery is not passed on
  - Because the fuel percentage changed
answer: Because the surcharge is a share of the agreed delivery price, so the overbilled delivery is not passed on
explanation: >-
  Working it out on what was billed would agree part of the overcharge. The finding shows both differences: £345.50 on
  the delivery and £32.82 on the surcharge.
```

```question
id: half-even
prompt: 8.5% of £365.00 is 3,102.5 pence. What does Acme Northern Freight's card, which rounds half even, agree?
options:
  - £31.02
  - £31.03
answer: £31.02
explanation: >-
  Half even takes a half to the nearest even penny, 3,102. Half up would give 3,103. The carrier billed £31.03, a
  penny over.
```

```question
id: paid-before
prompt: acme-logistics paid Acme Northern Freight's pallet exchange fee in October. What does the auditor do with November's?
options:
  - Disputes all of it, and says in the evidence that it was paid before
  - Approves it, because it matches last month's bill
answer: Disputes all of it, and says in the evidence that it was paid before
explanation: >-
  The fee is not on the rate card, so it was never agreed. A payment made before the auditor existed is a reason to
  look at October too, never a reason to approve November.
```

```question
id: waiting
prompt: On 21 November, ACM-200203's departure has not arrived. What is its detention line?
options:
  - Waiting for evidence, because November can still receive late events
  - Overcharged by all of it, because nothing proves the wait
answer: Waiting for evidence, because November can still receive late events
explanation: >-
  The departure arrives on 23 November. Disputing the line on the 21st would send the carrier a dispute that is wrong
  two days later.
```

## Hands-on

`main.py` holds the card's shapes and `load_cards`, `Paid` and `load_history`, `Finding`, `load_events`, and step 2.4's `tier_for` and `fuel_percent`, step 2.3's weight as `chargeable_kg`, and step 5.5's `visits`. The earlier steps' code is in its own files beside it. Write two functions, and read `test_main.py` first:

- `agreed_price(match, card, events, watermark)` prices one line and gives each step to its price, or None while the events cannot prove it.
- `audit(joined, cards, events, watermark, history)` gives every line its finding.

Press **Run tests**. Red at the start is normal.

**Then run it.** In a second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/84   # this step's folder: 84 is step 8.5
python main.py
```

It audits November on 21 and 24 November and prints every line that is not agreed, with its evidence: on the 24th, ACM-200203's detention is agreed, and the rest are unchanged.

## Recap and next

Every line priced by its own card and its own rounding, detention only for proven minutes, no fee agreed that the card does not hold, and every difference explained. **Next:** step 8.6 gates the loads and builds the report for finance.
