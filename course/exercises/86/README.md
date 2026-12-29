# A dispute for a person to approve

## Concept

Step 8.6 tells finance that Acme Haulage overcharged four lines in November, £410.26 in all. Someone now writes to Acme Haulage's accounts lead: these lines, these amounts, and why, in words the carrier will accept. That email is the auditor's second model step, and the one most likely to go wrong in public. It goes outside the company, so a mistake in it is seen by a customer's supplier, and the material it is written from holds personal data: Acme Haulage's note on INV-8102 line 5 names the driver who waited at the gate, and gives her mobile number.

This step drafts the dispute with a model, keeps every person out of what the model is sent, checks the draft, and sends nothing until a named person approves exactly the text that goes.

## Theory

**Send the model only what it needs (step 7.3).** The UK GDPR's data minimisation principle says that personal data must be "adequate, relevant and limited to what is necessary" for its purpose, as the [Information Commissioner's Office explains](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/data-minimisation/). A dispute needs the line, the amounts and the evidence; it does not need who drove the lorry. So `model_input` sends, for each overcharged line of one carrier, only its invoice and line number, consignment, charge, billed, agreed, difference, evidence and note, and nothing else: no file name, no row, no customer. The invoice number, the charge, every step of the evidence and the note are all redacted, because a carrier writes each of them and can name a person in any.

**A keyed pseudonym, not a plain hash (step 7.3).** The note still matters ("the driver waited at the gate"), so it is sent with each person replaced. `people.json` is the register of people the notes can name, kept by acme-logistics' data protection lead. Step 7.3's `PHONE`, `pseudonym` and `redact` are given here byte for byte (a repository test checks it): `redact` reads the text once, every UK mobile number (with +44, (0), spaces, hyphens or brackets) and every full name before any single word, and replaces each mention of a person with their pseudonym in square brackets and each mobile number with "[phone]". The pseudonym is an [HMAC](https://docs.python.org/3/library/hmac.html) of the name with a secret key: the same name always gives the same pseudonym, so a person reading many notes can see they are about the same driver, but nobody without the key can work back to the name. A plain hash would not do: anyone can hash every name in a list of drivers and match the results. In this step the key is a fixed example for the tests; in production it comes from the customer's secret store, as course 7 sets up.

**Check the draft as well (defence in depth).** The model never sees the driver's name, and the draft can still hold one: a model can repeat a name from somewhere else, or a person edits the draft before it is approved. `dispute_replies.json`'s `names_driver` reply does exactly that. So `draft_problems` checks the draft itself: no mention of anyone in the register, found as `redact` finds them, and no phone number. Its message never repeats the name, because the message is shown on screen and kept in logs, and the whole point is that the name goes nowhere. It also checks that the draft gives every disputed line with its difference on the same line of text, as whole words, so "INV-8102 line 1" is not found in "INV-8102 line 10", and asks for the total, also as a whole word, so £30.00 is not found in £130.00: `misses_a_line` drops INV-8103 line 2 and asks for £408.32.

**What the checks do not cover.** `draft_problems` checks that the draft names nobody and gives every disputed line and the total. It does not refuse a draft that adds a line or an amount that is not in what was sent: the person's approval of the exact text is the only safeguard against that, so they read the whole draft before they approve.

**A person approves exactly this text.** The model drafts; a person decides. `send` refuses a draft with problems, even an approved one; a draft nobody approved; and an approval of another text. An approval holds the SHA-256 hash of the exact text the person read, so a draft changed after it was approved, even by one character, is not the draft they approved. Course 3, [MCP servers and agent skills for customer systems](https://github.com/IcodeNet/icode-course-fde-agents), puts a person's approval in front of every change an agent makes to a customer's system; this is the same rule for one email.

## Check questions

```question
id: keyed
prompt: Why is the pseudonym an HMAC with a secret key and not a plain SHA-256 of the name?
options:
  - Because anyone can hash a list of drivers' names and match a plain hash; without the key they cannot
  - Because a plain hash is too long to put in a note
answer: Because anyone can hash a list of drivers' names and match a plain hash; without the key they cannot
explanation: >-
  Names come from a small set that anyone can guess. A keyed hash keeps the pseudonym stable for people who hold the
  key and useless to anyone who does not.
```

```question
id: why-check-draft
prompt: The model was never sent the driver's name. Why does draft_problems still look for names?
options:
  - Because a draft can hold a name the model was not sent, from elsewhere or from a person's edit
  - It does not need to; the check is only for the tests
answer: Because a draft can hold a name the model was not sent, from elsewhere or from a person's edit
explanation: >-
  Keeping data out of the input is the first defence; checking the output is the second. The email leaves the company,
  so both are worth having.
```

```question
id: approval-hash
prompt: A person approves a draft, then someone fixes a typo in it. What does send do?
options:
  - It refuses, because the approval is for another text
  - It sends it, because the change is small
answer: It refuses, because the approval is for another text
explanation: >-
  The approval is the hash of the exact text the person read. Any change, however small, needs a new approval.
```

```question
id: no-name-in-message
prompt: Why does the problem say "the draft names a person in the register" and not which person?
options:
  - Because the message is shown and logged, and the name must go nowhere
  - Because the register has no names
answer: Because the message is shown and logged, and the name must go nowhere
explanation: >-
  A check that copies the name into its message moves the personal data into the logs. The person reviewing the draft
  can see it there.
```

## Hands-on

`main.py` holds `Person`, `Draft`, `Approval`, `Sent`, `load_people`, step 7.3's `pseudonym` and `redact`, `mentions`, which finds every mention of a person as `redact` does, `recorded_client`, and `draft_dispute`, which makes the one call to the model and uses your `draft_problems`. The earlier steps' code is in its own files beside it. Write three functions, and read `test_main.py` first:

- `model_input(findings, carrier, people, key)` builds what the model is sent for one carrier.
- `draft_problems(text, sent, people)` lists what stops a draft from being approved.
- `send(draft, approval, outbox)` sends a draft only with a person's approval of exactly its text.

Press **Run tests**. Red at the start is normal.

**Then run it.** In a second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/86   # this step's folder: 86 is step 8.7
python main.py
```

It shows line 5's note as the model receives it, stops the draft that names the driver, refuses to send the good draft until it is approved, then sends it with the approver's name.

## Recap and next

The model is sent the lines and the evidence and no person; the draft is checked for names, numbers, every line and the total; and nothing leaves until a named person approves exactly its text. **Next:** step 8.8 measures the whole auditor against the brief and writes the handover note.
