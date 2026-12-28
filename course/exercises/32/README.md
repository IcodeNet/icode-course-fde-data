# Keys written many ways

## Concept

Step 3.1 leaves 13 lines, each once. To price a line, it must be joined to its shipment, and the join compares the consignment reference on both sides. Acme Haulage writes acme-logistics' references in its own ways: shipment ACM-104232 arrives as `ACM-104232`, `acm 104232` or `104232`. Postcodes and carrier names arrive just as varied. A join on the text as written matches only the spelling that is already acme-logistics' own, and misses every other, and the lines quietly go unchecked, which is step 0.2's second finding.

Step 0.2's `normalise_ref` showed the idea in one line: letters and digits only, in capitals, with `ACM` in front of a reference of digits only. This step makes it a set of rules a team can trust, for three kinds of key. `variants.json` holds every way each was written in October's files (invented): 15 references, 12 postcodes and 13 carrier names, including the ones that must **not** be turned into a key.

## Theory

**A normalised key is a second column, never a replacement.** The rule writes each value one way (the **normalised key**) and keeps the value as written beside it. The join uses the key. A dispute, an audit or a better rule next month needs the original: the carrier's `acm 104232` is what is on their invoice, and the evidence sent back to them must quote it. A pipeline that overwrites the reference loses that, and cannot be checked or fixed later.

**A rule removes differences that do not matter, and nothing else.** Case, spaces and separators do not change which shipment a reference names. A wrong character does. So:

| Kind | The rule | Written | Key |
|---|---|---|---|
| Reference | In capitals, with spaces, hyphens (`-`), slashes (`/`) and full stops removed, it must be `ACM` and six digits, or six digits alone; the key is `ACM-` and the six digits, as acme-logistics writes it | `acm 104232`, `104234`, `ACM/104236` | `ACM-104232`, `ACM-104234`, `ACM-104236` |
| Postcode | In capitals with every space removed, it must be shaped like a UK postcode; the key has one space before the last 3 characters | `le119zy`, ` LE11  9ZY ` | `LE11 9ZY` |
| Carrier name | In lower case, with runs of spaces made one and a final `Ltd`, `Ltd.` or `Limited` removed, it must be one of acme-logistics' three carriers exactly | `ACME HAULAGE`, `Acme Haulage Ltd.` | `Acme Haulage` |

A value that does not fit gets **no key** (`None`), never a guess.

**A UK postcode has two parts.** The [Office for National Statistics](https://www.ons.gov.uk/methodology/geography/ukgeographies/postalgeography) describes a postcode as an outward code of 2 to 4 characters (the area and district, such as `LE11`) and an inward code of 3 characters (a digit and two letters, such as `9ZY`). People drop the space or add two, but the inward code is always the last 3 characters, so the space can be put back in exactly one place. The rule checks the shape, not that the postcode exists: that needs a postcode file, such as Royal Mail's, and every postcode in this course is invented on purpose.

**The mistake to avoid: a rule that repairs typing mistakes.** `ACM-1O4236` has the letter O where a zero belongs. It is tempting to add "O becomes 0" to the rule, because then it matches ACM-104236, a real shipment. But the rule cannot know that the carrier meant 104236: it may be a different shipment typed wrongly, or a reference from another customer. A rule that changes it has made a decision about money with nobody looking. So `ACM-1O4236` gets no key, and stays unmatched. Step 3.4 scores how close it is to each real reference and sends it to a person. The same holds for `ACM-10423` (a digit missing), `ACM-1042311` (one too many) and `ACX-104231` (another prefix).

**Digits means 0 to 9.** In Python, `\d` in a pattern for text matches any character that Unicode calls a decimal digit, including Arabic-Indic digits such as `١٠٤٢٣١` ([Python's `re` documentation](https://docs.python.org/3/library/re.html#regular-expression-syntax)). No carrier's system means those as an acme-logistics reference, so the rule writes `[0-9]`.

**A carrier name is looked up, not guessed.** "Acme Freight" and "Acme Haulage (North)" both start like a carrier, and neither is one. "Ltd" is removed only at the end of a name, so "Acme Ltd Haulage" is not Acme Haulage either. A rule that takes the closest name would put another company's invoice on Acme Haulage's account. A name that is not on the list gets no key, and someone adds it to the list (and to the tests) once they know which carrier it is.

**Every variant seen has a test.** The tests hold the expected key of every value in `variants.json`, and the first test fails if the file and the tests list different values. When a new month brings a new way of writing a reference, it is added to both, and the rule is changed only if the new test needs it. That is how a normalisation rule stays safe: each change is checked against every variant it has ever met.

**What October's lines come to.** 12 of the 13 lines get a reference key. `ACM-104299` gets one, because it is shaped like a reference; whether it is a shipment is for the join to say, in step 3.3. `ACM-1O4236` gets none.

## Check questions

```question
id: keep-original
prompt: Why keep "acm 104232" beside its key ACM-104232, rather than replacing it?
options:
  - Because Polars cannot change a column in place
  - Because the value as written is the evidence of what the carrier sent, needed for a dispute, an audit or a better rule later
  - Because the key is only needed once
answer: Because the value as written is the evidence of what the carrier sent, needed for a dispute, an audit or a better rule later
explanation: >-
  The join uses the key; people and carriers read the original. Overwriting it loses what cannot be rebuilt.
```

```question
id: letter-o
prompt: A colleague suggests adding "replace the letter O with 0" to the reference rule, so that ACM-1O4236 matches the shipment ACM-104236. What is wrong with that?
options:
  - Nothing. It is clearly a typing mistake
  - The rule would decide which shipment a charge belongs to with nobody checking, and the carrier may have meant another shipment
  - It is slower
answer: The rule would decide which shipment a charge belongs to with nobody checking, and the carrier may have meant another shipment
explanation: >-
  A normalisation rule removes differences that do not matter. A wrong character matters. The near match goes to a
  person, as step 3.4 does.
```

```question
id: postcode-space
prompt: What key does the rule give "ng79zx"?
options:
  - NG79ZX
  - NG7 9ZX
  - NG79 ZX
answer: NG7 9ZX
explanation: >-
  The inward code is always the last 3 characters, a digit and two letters, so the one space goes before them.
```

```question
id: new-variant
prompt: In your own words, what should happen when next month's file writes a reference in a way never seen before?
answer: >-
  Add the new way to the list of variants and to the tests, with the key it should have, or with no key if it should
  not match. Then change the rule only if the new test fails, and check that every earlier variant still gets the
  same key.
explanation: >-
  The tests are the memory of every variant the rule has met, so a change for one cannot quietly break another.
```

## Hands-on

`main.py` holds the `Line` and `KeyedLine` models, the loaders, and the patterns and carrier list the rules use (`SEPARATORS`, `REFERENCE`, `POSTCODE`, `LEGAL_FORM`, `CARRIERS`). Write four functions, and read `test_main.py` first:

- `normalise_ref(written)`, `normalise_postcode(written)` and `normalise_carrier(written)` each return the key, or `None` when the value does not fit.
- `add_keys(lines)` returns each line unchanged, with its `ref_key` and `carrier_key` beside it.

Press **Run tests**. Red at the start is normal; the test that `variants.json` and the tests list the same values passes from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/32   # this step's folder: 32 is step 3.2
python main.py
```

It prints the key for every variant seen, then October's lines with their reference keys.

## Recap and next

References, postcodes and carrier names now have one way of being written, beside the way they arrived, and a value that does not fit gets no key instead of a guess. **Next:** step 3.3 joins the lines to the shipments on those keys, without counting any charge twice and without losing a line that matches nothing.
