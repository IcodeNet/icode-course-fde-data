# Weights and chargeable weight

## Concept

Steps 2.1 and 2.2 make every amount exact and in one currency. A price on the rate card is not a price per invoice line, though: it depends on the weight, and weights arrive in two units. Step 0.1 finds Acme Northern Freight's contract naming its weight unit "tonnes", which is no unit a program knows, and this course's files hold some weights in kilograms (`kg`) and some in tonnes (`t`, 1,000 kg). A pipeline that reads `0.42` as kilograms prices a 420 kg pallet as if it weighed less than a bag of sugar.

There is a second, quieter problem. A pallet of foam weighs little and fills a whole bay of the lorry, so carriers do not price by weight alone. Acme Haulage's rate card prices by **chargeable weight**: the larger of what a consignment weighs and its **volumetric weight**, what it would weigh if its space were filled at the carrier's agreed density. `consignments.csv` holds five invented consignments, each with its weight as written and its pallets' size in centimetres.

## Theory

**One unit, exactly.** Every weight becomes exact kilograms with `Decimal`: `0.42 t` is 420 kg, `1.5355 t` is 1,535.5 kg. Units are compared exactly, as step 0.1 says: `kg` and `t` are known, and `KG`, `tonnes` or `lb` are refused with a reason, because a guess about a unit is wrong by a factor of 1,000 or 2.2. A weight that is not a number above zero (`0`, `-820`, `heavy`) is refused too: nothing that is shipped weighs nothing.

**Volumetric weight.** The carrier's rate card gives a **divisor**: how many cubic centimetres count as one kilogram. Acme Haulage's is 3,000 cm³ per kg (an invented figure, of the size road carriers use), so a full cubic metre, 1,000,000 cm³, counts as 333.33 kg:

```text
volumetric kg = length cm × width cm × height cm × pallets ÷ 3,000
```

One pallet of 120 × 100 × 150 cm is 1,800,000 cm³, so 600 kg. The units matter: the divisor is per cubic **centimetre**. Applying it to the size in metres (1.2 × 1.0 × 1.5 = 1.8 m³) gives 0.0006 kg, and every bulky pallet is priced as if it weighed nothing. Some carriers write the same rule as kilograms per cubic metre (333 kg per m³); the card says which, and the code follows the card.

**Chargeable weight.** The larger of the two, rounded **up** to the next whole kilogram, as Acme Haulage's card says. A weight that is already whole stays as it is:

| Consignment | Weighs | Volumetric | Chargeable |
|---|---|---|---|
| ACM-104401 | 820 kg | 320 kg | 820 kg: priced by weight |
| ACM-104402 | 0.42 t, so 420 kg | 600 kg | 600 kg: priced by space |
| ACM-104403 | 1.5355 t, so 1,535.5 kg | 480 kg | 1,536 kg: rounded up |
| ACM-104404 | 640 kg | 2 pallets, 880 kg | 880 kg |
| ACM-104405 | 240 kg | 253.33 kg | 254 kg |

Rounding up is part of the carrier's terms, like rounding money in step 2.1: written on the card, and applied once, at the end, to the exact larger weight.

**Where the numbers come from at work.** The actual weight comes from the carrier's weighbridge or the warehouse's scales; the size from the booking or a scanner at the depot. When the two sources disagree, the dispute is about evidence, and Module 6 records which source each number came from.

## Check questions

```question
id: tonnes
prompt: A consignment's weight is written 0.42 with the unit t. What is its weight in kilograms?
options:
  - 0.42 kg
  - 420 kg, because a tonne is 1,000 kg
  - 42 kg
answer: 420 kg, because a tonne is 1,000 kg
explanation: >-
  Reading tonnes as kilograms is wrong by a factor of 1,000. Every weight becomes exact kilograms before anything is
  priced.
```

```question
id: volumetric
prompt: One pallet of 120 × 100 × 150 cm, and a divisor of 3,000 cm³ per kg. What is its volumetric weight?
options:
  - 0.0006 kg, from 1.8 cubic metres divided by 3,000
  - 600 kg, from 1,800,000 cubic centimetres divided by 3,000
  - 1,800 kg
answer: 600 kg, from 1,800,000 cubic centimetres divided by 3,000
explanation: >-
  The divisor is per cubic centimetre, so the size must be in centimetres. Using metres makes every bulky pallet
  weigh almost nothing.
```

```question
id: chargeable
prompt: A pallet weighs 420 kg and its volumetric weight is 600 kg. What does Acme Haulage price it by?
options:
  - 420 kg, its actual weight
  - 600 kg, the larger of the two
  - 510 kg, the average
answer: 600 kg, the larger of the two
explanation: >-
  It takes the space of a 600 kg pallet, so it is priced like one. A heavy, small pallet is priced by its weight.
```

```question
id: why-round-up-last
prompt: In your own words, why is the chargeable weight rounded up once, at the end, rather than each weight being rounded on its own first?
answer: >-
  Because the card defines the calculation as the larger weight, rounded up, and the code follows the card exactly.
  Here rounding first would give the same whole kilogram, but both exact measurements are kept as evidence for a
  dispute, so the only rounded number is the one the card names. With money in step 2.1, rounding first really does
  change the total, so the habit of rounding once, where the agreement says, matters.
explanation: >-
  Exact until the last step, then the agreed rule, once.
```

## Hands-on

`main.py` holds the `Consignment` model, `load_consignments`, `KG_IN` (kilograms in each unit) and `DIVISOR_CM3_PER_KG`. Write three functions, and read `test_main.py` first:

- `to_kg(weight, unit)` turns a weight written as text in its unit into exact kilograms, and refuses an unknown unit or a weight that is not above zero.
- `volumetric_kg(consignment, divisor)` gives the volumetric weight in exact kilograms, not rounded.
- `chargeable_kg(actual_kg, volumetric)` gives the larger of the two, rounded up to a whole kilogram.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/24   # this step's folder: 24 is step 2.3
python main.py
```

It prints each consignment's actual, volumetric and chargeable weight.

## Recap and next

Every weight is now exact kilograms, and every consignment has the one weight its carrier prices by. **Next:** step 2.4 turns Acme Haulage's rate card into data: the weight tiers, the fuel surcharge by week, and the agreed fees.
