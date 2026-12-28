# Near matches, with a person to decide

## Concept

Step 3.3 keeps two of October's lines that match no shipment: INV-7003 line 3, `ACM-104299` (£515.00), and INV-7004 line 1, `ACM-1O4236` (£330.00), with the letter O where a zero belongs. Step 3.2 refuses to repair `ACM-1O4236` by a rule, because a rule cannot know which shipment the carrier meant. But leaving £845.00 unchecked is not an answer either. This step measures how close each unmatched reference is to every real one, decides which matches are safe to make without a person, and puts every other line in a **review queue**: a table a person works through, with the evidence for each line.

`unmatched.csv` holds the two lines, and `shipments.csv` the seven real references, as in step 0.2. Both are invented.

## Theory

**A similarity score says how close two strings are, not what was meant.** [RapidFuzz](https://pypi.org/project/rapidfuzz/3.14.7/)'s `fuzz.ratio` scores two strings from 0 (nothing in common) to 100 (the same). Its docstring in RapidFuzz 3.14.7, the version the course pins, calls it the "normalized Indel similarity": it counts the characters you would have to delete or insert to turn one string into the other (the **Indel distance**), compares that with the two strings' total length, and takes the rest as the score. `ACM1O4236` and `ACM104236` differ in one character, so turning one into the other takes one delete and one insert: 2 edits in 18 characters, and 100 × (1 − 2/18) = **88.9**. `tests/test_library_behaviour.py` in the course repository checks this figure with the pinned RapidFuzz.

Both references are compared after the given `clean`: capitals, separators removed, and `ACM` in front of digits alone, so that case and hyphens do not lower the score. The letter O stays a letter, so the score measures it.

What the score cannot do is tell a typing mistake from another shipment. `ACM-104238`, one wrong digit, scores 88.9 against every one of the seven real references, exactly as `ACM-1O4236` does against one. A high score is a reason to look, never proof.

**Three rules, agreed with finance, decide when no person is needed.** They are constants in `main.py`, so finance can read them and a change to them is reviewed:

| Rule | Value | Why |
|---|---|---|
| A **threshold**: a real reference is a candidate only if it scores at least this | 85.0 | One wrong character in a nine-character reference scores 88.9; two score 77.8, which is too far to be the same reference |
| **No tie**: the best score must belong to one candidate only | | Two equally close references are two possible shipments, and only a person can choose |
| A **money limit**: a line of at least this much, billed or credited, always goes to a person | £100.00 for a line in pounds, €100.00 for a line in euros | A wrong match on a large charge costs more than the minutes a person spends checking it. Finance agreed one limit per currency, so an amount is compared in its own currency, never converted, and the limit does not move with the exchange rate |

A reference that is empty once cleaned is never a candidate: two empty strings score 100, and an empty reference names no shipment.

A line is matched automatically only when it has candidates, its best score is not shared, and its amount is below the limit. Otherwise it goes to a person with the first reason that applies, in that order.

**A tie is never settled by order.** RapidFuzz's `process.extract` returns the best matches first, and its docstring says that "when multiple choices have the same similarity, they are sorted by their index": by where they come in the list you passed. Taking the first would make the match depend on the order of the shipments export, which can change any day. So `candidates` sorts by score, then by reference, so the same inputs always give the same list. `decide` sends every tie to a person, naming all the tied references. Scores are rounded to one decimal place before they are compared, so two references that are equally close always tie. Each real reference is scored on its own, even when two of them are written alike, so a second spelling of a reference in the shipments export is a tie for a person, never a quiet duplicate. `tests/test_library_behaviour.py` checks the tie order with the pinned RapidFuzz too.

**October's review queue.** Neither line is matched automatically:

| Line | Written | Amount | Best candidate | Reason |
|---|---|---|---|---|
| INV-7003 line 3 | `ACM-104299` | £515.00 | none | no reference scores 85.0 or more |
| INV-7004 line 1 | `ACM-1O4236` | £330.00 | ACM-104236 (88.9) | £330.00 is at or above the £100.00 limit for an automatic match |

A person reading the second row can check ACM-104236's delivery against the invoice and confirm the match in a minute; the first row is a question for the carrier. Each review keeps its candidates and its reason, so the decision is evidence too. Had the £45.00 tail lift on INV-7004 been written `ACM-1O4236`, it would have been matched automatically to ACM-104236, with the reason "ACM-104236 scores 88.9, the only best match".

**What the step does not do.** It does not record what the person decides. In production each decision is stored with who made it, when, and the match it gives, so the line can be priced and the decision audited. Course 5, [Eval gates and production monitoring](https://github.com/IcodeNet/icode-course-fde-evals), measures a system's decisions against trusted answers; the same idea tells you, with numbers, whether a threshold of 85.0 is safe before anyone relies on it.

## Check questions

```question
id: score-meaning
prompt: ACM-1O4236 scores 88.9 against ACM-104236. What does that score tell you?
options:
  - That the carrier meant ACM-104236
  - That the two references are one character apart; it is a reason to look, not proof, because a wrong digit scores the same
  - That the match is 88.9% likely to be right
answer: That the two references are one character apart; it is a reason to look, not proof, because a wrong digit scores the same
explanation: >-
  fuzz.ratio measures edits against length. ACM-104238 scores 88.9 against all seven real references, so a score
  alone cannot say which shipment was meant.
```

```question
id: money-limit
prompt: A £330.00 delivery has one candidate at 88.9, above the 85.0 threshold. Why does it still go to a person?
options:
  - Because 88.9 is too low
  - Because the line is at or above the £100.00 limit, and a wrong match on a large charge costs more than a person's check
  - Because every delivery goes to a person
answer: Because the line is at or above the £100.00 limit, and a wrong match on a large charge costs more than a person's check
explanation: >-
  The money limit applies however close the match is. Below it, a unique candidate above the threshold is matched
  automatically, with its reason kept.
```

```question
id: tie-order
prompt: ACM-10423 (a digit missing) scores 94.1 against all seven real references. What should happen?
options:
  - Match it to the first one in the shipments file
  - Match it to the one with the latest delivery
  - Send it to a person, naming all seven, because a tie is never settled by order
answer: Send it to a person, naming all seven, because a tie is never settled by order
explanation: >-
  RapidFuzz orders equal scores by their place in the list it was given, which says nothing about which shipment
  was meant.
```

```question
id: why-queue
prompt: In your own words, why is the review queue a table with a reason on every row, rather than a list of references?
answer: >-
  Because the person who works through it needs everything to decide without running code: which line, what was
  written, how much money, the best candidates with their scores, and why the pipeline did not decide itself. The
  same table is the record of what was asked and why, which an auditor can check later.
explanation: >-
  A queue without reasons gets every row checked from scratch, or none of them.
```

## Hands-on

`main.py` holds the `Line`, `Candidate` and `Review` models, the loaders, `to_minor`, `money`, `clean`, the rules (`THRESHOLD`, `LIMITS`, `PLACES`) and `queue`, which turns the reviews for a person into a table. Write two functions, and read `test_main.py` first:

- `candidates(written, refs)` returns every real reference that scores at least the threshold, best first, with ties in the order of the reference.
- `decide(line, refs)` matches the line automatically only when nothing makes it unsafe, and otherwise gives the reason it goes to a person.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/36   # this step's folder: 36 is step 3.4
python main.py
```

It decides each of October's two unmatched lines and prints the review queue.

## Recap and next

Every line that matched nothing now has its closest real references and a decision: matched automatically when it is safe, or sent to a person with the reason. **Next:** the recap of Module 3.
