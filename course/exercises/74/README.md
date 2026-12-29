# Personal data in a freight pipeline

## Concept

**The goal of this step:** give the AI step what it needs from the delivery notes, and nothing that says who anyone is: each driver as a pseudonym made with a keyed hash, every known name and every UK mobile number removed from the free text, and no field the AI step has no use for.

Step 7.2's report is for finance, and holds amounts, not people. The evidence behind a detention charge is different. Drivers type delivery notes on their handsets, and the transport system sends them with the events of [Module 5](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/50/README.md): the driver's name and mobile number, the name of whoever signed, and free text such as "Gareth said the bay was full, so driver Aisha Patel waited two hours". Module 8's AI step reads these notes to draft a dispute. It needs to know what happened, and whether two claims involve the same driver. It does not need to know who anyone is.

| File | What it holds |
|---|---|
| `delivery_notes.csv` | Five delivery notes from October: the consignment, the driver's name and mobile number, the recipient's name (empty when nobody signed), the note as typed, and the day |

Every person, note and phone number is invented. The phone numbers are in the range that Ofcom, the UK's communications regulator, keeps [for TV and radio drama](https://www.ofcom.org.uk/phones-and-broadband/phone-numbers/numbers-for-drama) (07700 900000 to 900999), so none of them belongs to a real person.

## Theory

**Which fields are personal data.** The UK GDPR (the UK's version of the EU's General Data Protection Regulation, the law on personal data) covers information about people. The Information Commissioner's Office (ICO), the UK regulator, explains [what personal data is](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/personal-information-what-is-it/what-is-personal-data/what-is-personal-data/): "The UK GDPR only applies to information which relates to an identifiable living individual", and "a name and a corporate email address clearly relates to a particular individual and is therefore personal data". Here, the driver's and the recipient's names and the mobile number are personal data, and so is any note that names them. An invoice line for a consignment is not, until it is joined to a note that says who drove it.

**Minimisation: send only what the step needs.** Data minimisation is one of the UK GDPR's seven [data protection principles](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/). The ICO's [guide to the principles](https://ico.org.uk/media/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles-0-0.pdf) says the data must be "adequate", "relevant" and "limited to what is necessary – you do not hold more than you need for that purpose". So `ModelNote` has no phone field and no recipient field at all: the AI step cannot leak what it was never given. A field removed is safer than a field hidden, because nothing downstream can show it by mistake.

**A pseudonym, so that the AI step can still tell people apart.** Whether the same driver is behind two detention claims matters to a dispute. **Pseudonymisation** replaces the name with a value that stands for the person without naming them: "person-633bafd6a7ec" for Tom Reed on every note. The ICO's page on [pseudonymisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/pseudonymisation/) is clear about what it is not: "Pseudonymised data is personal data in the hands of someone who holds the additional information", and pseudonymisation "is not a way of transforming personal data to the extent the law no longer applies". It reduces the risk if the AI step's input leaks; acme-logistics still owes the drivers everything the law asks.

**Why a plain hash is not enough.** A **hash** turns any text into a fixed-length value, and the same text always gives the same value. SHA-256 of "tom reed" is the same on every computer in the world, so anyone with a list of drivers' names can hash each one and see which matches: the pseudonym is reversed without breaking anything. The ICO's pseudonymisation page warns against hashing that does not use additional data "(eg a salt, pepper or encryption key)", because an attacker can compute the pseudonyms of likely values at scale (it calls this a dictionary search). A **keyed hash** mixes a secret key into the hash: Python's [`hmac`](https://docs.python.org/3/library/hmac.html) module makes an HMAC (a hash-based message authentication code) with SHA-256. Without the key, nobody can make the list of pseudonyms, and the test `test_without_the_key_nobody_can_find_the_name_by_hashing_a_list_of_names` checks that an unkeyed hash does not give the same value. The key is the "additional information": the ICO says "you must keep any additional information separated from the pseudonymised data", so it lives in a secrets store, never beside the data and never in the repository. `main.py` reads it from the environment, and the tests use a key that is not a secret.

**One person, one pseudonym, however the name is typed.** Handsets send "Aisha Patel", "Aisha  Patel" and "AISHA PATEL". `pseudonym` hashes the name with its spaces normalised and its case folded first, so all three are one person, as [step 3.2](https://github.com/IcodeNet/icode-course-fde-data/blob/main/course/exercises/32/README.md) normalises keys.

**Redaction before any AI step.** **Redaction** removes personal data from free text. The note's own fields say who it names, so `redact` replaces each known person's full name, and each word of it as a whole word, in any case, with that person's pseudonym in brackets, and every UK mobile number, listed or not, with `[phone]`. `PHONE` knows the usual ways a mobile number is written: `07700 900123`, `07700900123`, `07700-900123`, `(07700) 900123`, `+44 7700 900123` and `+44 (0)7700 900123`, with spaces, hyphens or a line break between the groups, and never inside a longer run of digits such as a reference number; a number written some other way, such as with dots, stays, which is one more reason to check the AI step's output too. Replacing each word catches "Gareth said" and "LLOYD signed"; matching whole words keeps "Reedham" as it is, and it still replaces "Reed beds", because over-redacting a note is safer than leaving a name in it. Two people can share a first name: Tom Reed drives and Tom Smith signs. So every full name is matched before any single word, and "Tom Smith signed" becomes Tom Smith's pseudonym; "Tom" on its own goes to the first person listed, the driver. `redact` reads the text once, from left to right, with phone numbers and names in one pattern, so a placeholder it has written, such as `[phone]`, is never read again as a name. [Course 5's step 1.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/14/README.md) teaches redaction with consistent placeholders; this step uses the keyed pseudonym as the placeholder, so the same driver reads the same in every note.

**Redaction removes only what it knows.** A nickname ("Tommy"), a misspelling, a part of a hyphenated name (`redact` splits names on spaces only, so "Ann" alone stays for Ann-Marie Cole), or a person the note's fields do not list stays in the text. So does a landline number, such as a depot's 0161 number: `PHONE` matches UK mobile numbers only. That is a limit, not a reason to skip redaction: the capstone also checks what the AI step writes, so that a draft that names a driver is caught before a person sends it.

**The law changes; check the source.** The ICO says its guidance on the principles is under review after the Data (Use and Access) Act 2025. Read its pages again when a customer's pipeline goes live; this lesson is not legal advice.

## Check questions

```question
id: unkeyed
prompt: The pipeline gives each driver the SHA-256 of their name as a pseudonym, with no key. Why is that not enough?
options:
  - Because SHA-256 is too slow
  - Because anyone with a list of names can hash each one and find which matches, so the pseudonym can be reversed without the pipeline's help
  - Because SHA-256 can give two names the same value
answer: Because anyone with a list of names can hash each one and find which matches, so the pseudonym can be reversed without the pipeline's help
explanation: >-
  The same name always hashes to the same value everywhere. A keyed hash (HMAC) depends on a secret, so nobody
  without the key can make the list of pseudonyms.
```

```question
id: still-personal
prompt: The AI step's input holds only pseudonyms and redacted notes. Is it still personal data under the UK GDPR?
options:
  - No, because no name is left
  - Yes, for acme-logistics, because it holds the key that links each pseudonym back to a driver
  - Only if the AI step is hosted outside the UK
answer: Yes, for acme-logistics, because it holds the key that links each pseudonym back to a driver
explanation: >-
  The ICO says pseudonymised data is personal data in the hands of someone who holds the additional information.
  Pseudonymisation lowers the risk; it does not take the data out of the law.
```

```question
id: minimise
prompt: Why does ModelNote have no phone field at all, rather than a phone field the AI step is told not to use?
options:
  - Because phone numbers are long
  - Because the AI step does not need it, and a field that is never sent cannot be shown, copied into a draft or leaked
  - Because Pydantic cannot hold phone numbers
answer: Because the AI step does not need it, and a field that is never sent cannot be shown, copied into a draft or leaked
explanation: >-
  Data minimisation: send what is necessary for the purpose and nothing more.
```

```question
id: limits
prompt: In your own words, what can redaction by known names miss, and what does the pipeline do about it?
answer: >-
  It misses anything it was not told about: a nickname such as "Tommy", a misspelt name, one part of a
  double-barrelled name on its own, such as "Jones" for Ann Smith-Jones, a person the note's fields do not list, and phone numbers that are not UK mobile
  numbers, such as landlines, or mobile numbers written another way, with full stops. So the pipeline also removes
  every UK mobile number by its shape, sends the AI step only the
  fields it needs, and checks the AI step's output for names before a person sends anything.
explanation: >-
  Redaction is one layer. Minimisation and a check on the output are the others.
```

## Hands-on

`main.py` holds `Note`, `ModelNote`, `load_notes` and `PHONE`, the pattern of a UK mobile number. Write three functions, and read `test_main.py` first:

- `pseudonym(name, key)` makes a person's pseudonym with HMAC-SHA256 under the key.
- `redact(text, people, key)` replaces every known name and every UK mobile number in free text.
- `for_model(notes, key)` gives the AI step only what it needs from each note.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/74   # this step's folder: 74 is step 7.3
python main.py
```

It prints what the AI step would see of each note. With no `ACME_PSEUDONYM_KEY` in the environment, it makes a random key for the run, so the pseudonyms change each time; set one (`export ACME_PSEUDONYM_KEY=any-practice-text`) to see them stay the same.

## Recap and next

The AI step now sees each driver as a pseudonym nobody can reverse without the key, notes with no known name and no UK mobile number (a landline or a number in another format can remain), and no field it does not need. **Next:** step 7.4 decides how long each table keeps what, and deletes a person's data without changing a total finance has seen.
