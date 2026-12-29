"""Step 8.3: Acme Euro Transport's invoices, which arrive as text, read by a model and held to the same contract.

Step 8.2 reads the carriers that send files. Acme Euro Transport sends each invoice as text, with amounts written the
European way (1.180,00). One model step reads it into structured output, as course 2 teaches, and nothing it returns
is trusted: every line must be on the invoice, the lines must add up to its total, and every line passes the same
contract checks as a line from a file. The model is played by recorded replies in recorded.json, through httpx2's
MockTransport, so no call leaves this computer, and it needs no key and no money. Everything is invented. Run it with
`python main.py`.
"""

import json
import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import anthropic
import httpx2
from anthropic.types import ParsedMessage
from common import AMOUNT, Load
from ingest import Contract, check_rows, load_contracts
from pydantic import BaseModel, ConfigDict, ValidationError

HERE = Path(__file__).parent
RECORDED = HERE / "recorded.json"
# The model named in each request. The recorded replies answer whatever the request names.
MODEL = "claude-haiku-5-5"
# An invoice of a few dozen lines is well under this; the limit stops a runaway reply.
MAX_TOKENS = 2000
SYSTEM = (
    "You copy the lines of a carrier's invoice into the schema, exactly as the invoice gives them. Write each amount"
    " with a full stop before the two decimal places and nothing between the thousands, as 1180.00. Leave out"
    " nothing, and add nothing that is not on the invoice."
)


class ExtractedLine(BaseModel):
    """One line of a text invoice, as the model reads it."""

    # As course 2 step 2.1: every field required, nothing extra, nothing converted on the way in.
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    line_no: int
    consignment_ref: str
    service: str
    quantity: int
    amount: str


class ExtractedInvoice(BaseModel):
    """A carrier's text invoice, as the model reads it."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    invoice_no: str
    invoice_date: str
    currency: str
    lines: list[ExtractedLine]
    total: str


@dataclass(frozen=True)
class ForAPerson:
    """A text invoice that a person must read, and why. Nothing from it is loaded. Given."""

    reasons: list[str]


def recorded_client(*names: str) -> tuple[anthropic.Anthropic, list[httpx2.Request]]:
    """An Anthropic client that sends nothing over the network, as in course 2. Given.

    Each request gets the next of the named replies from recorded.json. It returns the client and the requests it
    has made, so a test can read what would have left acme-logistics.
    """
    recorded = json.loads(RECORDED.read_text(encoding="utf-8"))
    replies = [recorded[name] for name in names]
    sent: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        reply = replies[min(len(sent), len(replies)) - 1]
        return httpx2.Response(reply["status"], headers=reply.get("headers", {}), json=reply["body"])

    client = anthropic.Anthropic(
        api_key="test-key-not-real",
        http_client=httpx2.Client(transport=httpx2.MockTransport(answer)),
        max_retries=0,
    )
    return client, sent


def as_in_text(amount: str) -> str:
    """An amount the way Acme Euro Transport writes it: 1180.00 as 1.180,00, and 94.40 as 94,40. Given."""
    whole = f"{Decimal(amount.replace(',', '')):,.2f}"
    return whole.replace(",", " ").replace(".", ",").replace(" ", ".")


def ask_for_invoice(client: anthropic.Anthropic, text: str) -> ParsedMessage[ExtractedInvoice]:
    """One call to `messages.parse` for one text invoice, with ExtractedInvoice as the `output_format`.

    It sends MODEL, MAX_TOKENS, SYSTEM and one user turn holding exactly the invoice's text.
    """
    raise NotImplementedError("Not implemented: ask_for_invoice")


def from_text(written: str) -> Decimal:
    """An amount the way Acme Euro Transport writes it, 1.180,00, read exactly. Given."""
    return Decimal(written.replace(".", "").replace(",", "."))


def printed_total(text: str) -> Decimal | None:
    """The total the invoice prints: the last word of the first row that starts with "Total", read with `from_text`,
    or None when no row starts with "Total" or its last word is not an amount. Given."""
    for row in text.splitlines():
        words = row.split()
        if words and words[0] == "Total":
            try:
                return from_text(words[-1])
            except ArithmeticError:
                return None
    return None


def header_value(text: str, label: str) -> str | None:
    """The word after `label` on the invoice's header, the rows before its first consignment row, or None: so a date
    or a code that appears further down, on a line or a note, is never read as the header's. Given."""
    for row in text.splitlines():
        if row.lstrip().startswith("ACM-"):
            return None
        words = row.split()
        size = len(label.split())
        for place in range(len(words) - size):
            if " ".join(words[place : place + size]) == label:
                return words[place + size]
    return None


def printed_currency(text: str) -> str | None:
    """The currency the invoice's column headings name, "EUR" in "Amount (EUR)", read from the headings' row (the one
    that starts with "Consignment") only, or None. Given."""
    for row in text.splitlines():
        if row.split()[:1] == ["Consignment"]:
            found = re.search(r"Amount \(([A-Z]{3})\)", row)
            return found.group(1) if found else None
    return None


def table_rows(text: str) -> list[str]:
    """The rows of the invoice's table, in order: the non-blank rows after the column headings (the row that starts
    with "Consignment") and before the first row that starts with "Total". Given."""
    found: list[str] = []
    started = False
    for row in text.splitlines():
        words = row.split()
        if words[:1] == ["Consignment"]:
            started = True
        elif started and words[:1] == ["Total"]:
            break
        elif started and words:
            found.append(row)
    return found


def grounding_problems(invoice: ExtractedInvoice, text: str) -> list[str]:
    """What the model returned that the invoice's text does not show, one line per problem, in this order:

    - the invoice number is not the one on the header (`header_value` after "Invoice"): "the invoice number
      <invoice_no> is not on the invoice"
    - the invoice date is not the one on the header (`header_value` after "Invoice date:"): "the invoice date
      <invoice_date> is not on the invoice"
    - the currency is not the one the column headings name (`printed_currency`): "the currency <currency> is not the
      invoice's"

    Each is compared with the value read from its own place on the invoice, never searched for anywhere in the
    text, where a delivery date or a code in a note could match it.
    - for each line whose amount is an amount (AMOUNT), in order: no row of the table (`table_rows`) is exactly that
      line, its consignment reference, its service, its quantity and its amount as the text writes it (`as_in_text`),
      in that order with only spaces between them, the whole row: "line <line_no>: <consignment_ref> <service>,
      <quantity> for <amount>, is not a row of the invoice". The text prints no line numbers, so a line's number is
      its place in the table: a line that is a row, but another one, is "line <line_no>: <consignment_ref>
      <service> is row <place> of the invoice". A line whose amount is not an amount is left to the contract.
    - the total the text prints (`printed_total`), found from the text and never from the reply: when there is none,
      "the invoice prints no total"; otherwise, when the reply's total is an amount and not that total, "the reply's
      total <total> is not the invoice's total <printed>", and when every line's amount is an amount and they do not
      add up to it, "the lines add up to <sum>, and the invoice's total is <printed>". Totals and sums are written
      with two decimal places.

    An empty list means every line is a row of the invoice, and the lines add up to the total it prints.
    """
    raise NotImplementedError("Not implemented: grounding_problems")


def extract(client: anthropic.Anthropic, text: str, file: str, contract: Contract) -> Load | ForAPerson:
    """The lines of one text invoice, held to the carrier's contract, or why a person must read it. In this order:

    - a reply that does not fit ExtractedInvoice (`messages.parse` raises Pydantic's ValidationError): "the reply is
      not an invoice"
    - `stop_reason` other than "end_turn": "the reply stopped early: <stop_reason>"
    - no `parsed_output`: "the reply holds no invoice"
    - `grounding_problems`, when there are any: every one of them, and nothing is loaded
    - otherwise, each line as a row in the auditor's field names (invoice_no, invoice_date, line_no and quantity as
      text, consignment_ref, charge from the service by the contract's newest version's `charges`, or the service in
      lower case, amount, the invoice's currency, and an empty note), held to the same contract as a file with
      `check_rows`: file `file`, the contract's carrier, and "<source> v<version>". What the contract refuses is
      quarantined there, exactly as a row of a file would be.
    """
    raise NotImplementedError("Not implemented: extract")


# Each recorded reply, and what it shows.
REPLIES = ["extracted", "european_amounts", "invented_line", "cut_off", "not_an_invoice"]


if __name__ == "__main__":
    contract = load_contracts().of("acme-euro-invoices")
    text = (HERE / "ET-5512.txt").read_text(encoding="utf-8")
    client, _ = recorded_client(*REPLIES)
    for name in REPLIES:
        result = extract(client, text, "ET-5512.txt", contract)
        if isinstance(result, ForAPerson):
            print(f"{name}: for a person: {'; '.join(result.reasons)}")
        else:
            print(f"{name}: {len(result.lines)} lines loaded, {len(result.quarantined)} quarantined")
