# Invoices that arrive as text

## Concept

Step 8.2 reads the carriers that send files. Acme Euro Transport sends each invoice as text, laid out for a person to read, with amounts written the European way: a full stop between the thousands and a comma before the cents, so one thousand one hundred and eighty euros is `1.180,00`. Its invoice ET-5512, beside `main.py`, has five lines and a total. Nothing in Modules 1 to 7 reads a page laid out for a person.

This is the auditor's one model step: a model reads the text into structured output, as [course 2, Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models), teaches in its Module 2. What this step adds is the rule the whole course stands on: nothing the model returns is trusted. Every line must be found on the invoice, the lines must add up to its total, and every line passes the same contract as a line from a file.

## Theory

**Structured output (course 2).** `ask_for_invoice` sends the invoice's text with `ExtractedInvoice` as the `output_format` of the Anthropic SDK's `messages.parse`. The SDK turns the class into a JSON schema, sends it with the request, and reads the reply back into the class. A reply that does not fit the class raises Pydantic's `ValidationError` before it reaches the auditor. The class is strict, as course 2's step 2.1 explains: every field is required and nothing extra is allowed.

**A reply that fits is not yet a right reply.** A schema checks a reply's shape, never its content. `recorded.json` holds five replies, written by hand so that each shows one way a reply goes wrong:

| Reply | What it does | What the auditor does |
|---|---|---|
| `extracted` | Copies the five lines faithfully | Loads them through the contract |
| `european_amounts` | Writes the amounts as the invoice does, `1.180,00` | Quarantines every line: the contract's amount rule refuses them, exactly as it refuses a file's row |
| `invented_line` | Adds a sixth line, a tail lift of €50.00, and a total that agrees with it | Sends the invoice to a person: line 6 is not on the invoice |
| `cut_off` | Stops at its token limit after two lines, and still parses | Sends it to a person: the reply stopped early |
| `not_an_invoice` | Leaves out required fields | Sends it to a person: the reply is not an invoice |

**Grounding: is every line on the invoice?** `grounding_problems` checks what a schema cannot. For each line, some row of the text must be exactly that line: its consignment reference, its service, its quantity and its amount written the way the text writes it (`as_in_text` turns `1180.00` into `1.180,00`), in that order, the whole row and nothing else, and at its own place in the table: the text prints no line numbers, so line 2 is the table's second row. So a pallet exchange read as a tail lift, or two hours of waiting read as one, is not on the invoice, and `8,00` is not found inside `48,00`. The invoice number and date must be the ones on the invoice's header, and the currency the one its column headings name, each read from its own place (`header_value`, `printed_currency`) and never searched for anywhere in the text, where a delivery date or a code in a note could match: a November invoice read as October's, or euros read as pounds, would be priced against the wrong card. The total is read from the text's own "Total" row (`printed_total`), never from the reply or from any other amount on the page: the lines' amounts, added exactly with `Decimal`, must equal it, and so must the reply's total. Notice that the invented reply's total agrees with its own lines: a model that adds a line, or leaves one out, can change its total to match. Only the check against the text finds it.

**One invented line stops the whole invoice.** When any grounding problem is found, nothing from that reply is loaded, not even the lines that look right: a reply that invented one line is not evidence for the others. A person reads the invoice, and the reasons say what to look at.

**The same contract as a file.** A grounded reply's lines become rows in the auditor's field names and go through step 8.2's `check_rows`, with the carrier's contract version. So a line from text is quarantined for exactly the reasons a line from a file is, with the same rules and the same lineage: file `ET-5512.txt`, its row and `acme-euro-invoices v1`. Skipping that step would let `1.180,00` reach the money code, which refuses it with an error that stops the whole run instead of quarantining one row.

**Personal data.** Before the text goes to the model, step 7.3's `redact` replaces every name in the register (`people.json`) and every UK mobile number, so a footer that says who to call reaches the model as a pseudonym and "[phone]". The reply is then grounded against that same redacted text.

**Every row once, whatever its amount.** Matching the total is not enough: a reply that leaves out a row of +100,00 and another of −100,00 still adds up. So every row of the table must be in the reply exactly once, by its place, whatever its amount, and the rows are loaded in that order, so each keeps its own row as its lineage. The total is read from the one "Total" row after the table; a "Total packages" line above the table is not it, two totals after the table are refused, and a total that is not an amount, such as `sNaN`, is never read as a number.

**A real model, if you want one.** The recorded replies cost nothing and give the same answer every time. Trying a real model is optional: course 2 shows how to send the same call to a free model on your own computer with Ollama, which `npm run local-model` prepares. This step's code and tests always use the recorded replies.

## Check questions

```question
id: schema-not-truth
prompt: The invented_line reply fits ExtractedInvoice exactly, and its total agrees with its six lines. Why is it sent to a person?
options:
  - Because line 6 cannot be found on the invoice's text
  - Because its total is wrong
answer: Because line 6 cannot be found on the invoice's text
explanation: >-
  A schema checks shape and a total checks arithmetic. Only a check against the text shows that the model added a line
  that is not there.
```

```question
id: european
prompt: The european_amounts reply writes 1.180,00. What happens to its lines?
options:
  - They are quarantined by the contract's amount rule, exactly as a row of a file would be
  - They are read as 1.18 euros
answer: They are quarantined by the contract's amount rule, exactly as a row of a file would be
explanation: >-
  Every extracted line passes the same contract as a line from a file. That is why the model's output never reaches
  the money code without it.
```

```question
id: whole-invoice
prompt: A reply has four faithful lines and one invented one. Why does the auditor load none of them?
options:
  - Because a reply that invented one line is not evidence for the others, so a person reads the invoice
  - Because four lines are too few to load
answer: Because a reply that invented one line is not evidence for the others, so a person reads the invoice
explanation: >-
  Loading the lines that look right would mix trusted and untrusted lines in one load. The person sees the reason and
  the whole invoice.
```

```question
id: cut-off
prompt: The cut_off reply parses and holds two correct lines. Why is it not loaded?
options:
  - Because it stopped at its token limit, so lines are missing
  - Because two lines cannot be checked
answer: Because it stopped at its token limit, so lines are missing
explanation: >-
  A reply that stopped early is incomplete, however well its first lines fit. The stop reason is checked before
  anything is read from it.
```

## Hands-on

`main.py` holds `ExtractedLine`, `ExtractedInvoice`, `ForAPerson`, `recorded_client`, which plays the model with the replies in `recorded.json` and needs no key, and `as_in_text`. `ingest.py` is step 8.2's solution. Write three functions, and read `test_main.py` first:

- `ask_for_invoice(client, text)` makes the one call to `messages.parse`.
- `grounding_problems(invoice, text)` lists what the reply says that the invoice does not.
- `extract(client, text, file, contract)` returns the invoice's load, or why a person must read it.

Press **Run tests**. Red at the start is normal.

**Then run it.** In a second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/82   # this step's folder: 82 is step 8.3
python main.py
```

It reads ET-5512 with each recorded reply in turn: five lines loaded, five quarantined, and three sent to a person, each with its reason.

## Recap and next

One model step, and nothing it returns trusted: every line found on the invoice, the lines adding up to its total, and every line held to the same contract as a file. **Next:** step 8.4 matches every line, from files and from text, to the shipment it bills.
