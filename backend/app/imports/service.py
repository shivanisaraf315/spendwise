import csv
import hashlib
import io
import json
import re
from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 5000
Column = Literal[
    "date",
    "description",
    "debit",
    "credit",
    "amount",
    "reference",
    "category",
    "balance",
    "currency",
]
ALIASES = {
    "date": ["date", "transaction date", "txn date", "value date", "posting date"],
    "description": [
        "description",
        "narration",
        "particulars",
        "details",
        "remarks",
        "transaction details",
    ],
    "debit": ["debit", "withdrawal", "debit amount", "withdrawal amt", "dr"],
    "credit": ["credit", "deposit", "credit amount", "deposit amt", "cr"],
    "amount": ["amount", "signed amount", "transaction amount"],
    "reference": [
        "reference",
        "transaction reference",
        "reference no",
        "ref",
        "transaction id",
        "utr",
    ],
    "balance": ["balance", "closing balance", "running balance"],
    "category": ["category"],
    "currency": ["currency", "currency code"],
}


class Upload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    account: UUID
    text: str
    mapping: dict[Column, int] | None = None
    convention: Literal["signed", "reverse", "split"] | None = None
    order: Literal["auto", "dmy", "mdy"] = "auto"
    edits: dict[int, dict[Column, str]] = Field(
        default_factory=dict, max_length=MAX_ROWS
    )
    selected: list[int] = Field(default_factory=list, max_length=MAX_ROWS)
    preview: str | None = None
    confirm: bool = Field(False, strict=True)
    retry: bool = Field(False, strict=True)


def read_csv(text):
    if (
        not text
        or len(text.encode("utf-8")) > MAX_BYTES
        or "\x00" in text
        or "\ufffd" in text
    ):
        raise ValueError
    text = text.removeprefix("\ufeff")
    first = text.split("\n", 1)[0]
    delimiter = max([",", ";", "\t"], key=first.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    headers = [col.strip() for col in next(reader, [])]
    if (
        not 2 <= len(headers) <= 64
        or len({h.casefold() for h in headers}) != len(headers)
        or any(not h or len(h) > 120 for h in headers)
    ):
        raise ValueError
    rows = []
    for row in reader:
        if not row:
            continue
        if len(row) != len(headers) or len(rows) >= MAX_ROWS:
            raise ValueError
        rows.append(row)
    if not rows:
        raise ValueError
    return headers, rows


def suggest(headers):
    clean = [re.sub(r"[^a-z0-9]+", " ", h.lower()).strip() for h in headers]
    return {
        key: clean.index(alias)
        for key, options in ALIASES.items()
        for alias in options
        if alias in clean
    }


def detect(headers, raw):
    mapping = suggest(headers)
    # Do not choose between multiple plausible mappings for the same field.
    for key in list(mapping):
        if sum(key in suggest([h]) for h in headers) > 1:
            del mapping[key]
    split = "debit" in mapping and "credit" in mapping and "amount" not in mapping
    ambiguous = False
    if "date" in mapping:
        for row in raw:
            value = row[mapping["date"]].strip()
            match = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-]\d{4}", value)
            if match and all(1 <= int(part) <= 12 for part in match.groups()):
                ambiguous = True
                break
    return {
        "suggested": mapping,
        "convention": "split" if split else None,
        "ambiguous": ambiguous,
    }


def money(value):
    raw = value.strip()
    if raw.startswith("(") and raw.endswith(")"):
        raw = "-" + raw[1:-1].strip()
    raw = re.sub(r"^([+-]?)(?:₹|INR|Rs\.?)\s*", r"\1", raw, flags=re.IGNORECASE)
    if not re.fullmatch(
        r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})+,\d{3})(?:\.\d{1,2})?",
        raw,
        re.ASCII,
    ):
        raise ValueError("Invalid INR amount")
    if len(raw) > 24:
        raise ValueError("Amount too large")
    number = Decimal(raw.replace(",", ""))
    if abs(number) >= 10**14:
        raise ValueError("Amount too large")
    return number


def parse_date(value, order):
    raw = re.sub(r"[-.]", "/", value)
    if re.fullmatch(r"\d{4}/\d{1,2}/\d{1,2}", raw):
        pattern = "%Y/%m/%d"
    elif re.fullmatch(r"\d{1,2}/[a-zA-Z]{3}/\d{4}", raw):
        pattern = "%d/%b/%Y"
    elif re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", raw):
        first, second, _ = map(int, raw.split("/"))
        if order == "auto" and first <= 12 and second <= 12:
            raise ValueError("Choose day or month first")
        if order == "auto" and second > 12:
            order = "mdy"
        pattern = "%m/%d/%Y" if order == "mdy" else "%d/%m/%Y"
    else:
        raise ValueError("Use a four-digit year")
    try:
        return datetime.strptime(raw, pattern).date()
    except ValueError as exc:
        raise ValueError("Invalid calendar date") from exc


def normalize(fields, upload, account, categories, today):
    if fields.get("currency", "INR").upper() != "INR":
        raise ValueError("INR only")
    posted = parse_date(fields["date"], upload.order)
    if posted > today:
        raise ValueError("Future transaction")
    description = fields["description"]
    ref = fields.get("reference", "")
    if not description or len(description) > 300:
        raise ValueError("Description must be 1–300 characters")
    if len(ref) > 100 or re.search(r"[\x00-\x1f]", description + ref):
        raise ValueError("Invalid description or reference")
    if fields.get("balance"):
        try:
            money(fields["balance"])
        except ValueError as exc:
            raise ValueError("Invalid balance") from exc
    if upload.convention == "split":
        debit = money(fields["debit"] or "0")
        credit = money(fields["credit"] or "0")
        if min(debit, credit) < 0 or bool(debit) == bool(credit):
            raise ValueError("Enter one positive debit or credit")
        amount = credit - debit
    else:
        amount = money(fields["amount"])
        if upload.convention == "reverse":
            amount = -amount
    if not amount:
        raise ValueError("Zero amount")
    kind = "income" if amount > 0 else "expense"
    label = fields.get("category", "").casefold()
    category = categories.get((kind, label)) if label != "uncategorized" else None
    context = description + " " + label
    if re.search(
        r"refund|revers|cash\s*back|chargeback|reimburse|returned",
        context,
        re.IGNORECASE,
    ):
        raise ValueError("Review separately as a linked refund")
    if re.search(
        r"transfer|self\b|own account|card (bill|payment)|repayment|credit card|cc payment|savings allocation",
        context,
        re.IGNORECASE,
    ):
        raise ValueError("Review separately as a transfer")
    flags = []
    if re.search(r"\b(imps|neft|rtgs|xfer|trf)\b", context, re.IGNORECASE):
        flags.append("Possible transfer")
    if posted <= account.as_of:
        flags.append("Included in opening balance · history only")
    if kind == "income":
        flags.append("Confirm income, not a refund or transfer")
    return {
        "date": posted,
        "kind": kind,
        "description": description,
        "amount": abs(amount),
        "category": category,
        "external_id": ref or None,
    }, flags


def parse(upload, account, cats, today, headers, raw):
    mapping = upload.mapping or {}
    required = {"date", "description"} | (
        {"credit", "debit"} if upload.convention == "split" else {"amount"}
    )
    if (
        not upload.convention
        or not required.issubset(mapping)
        or len(set(mapping.values())) != len(mapping)
        or any(i < 0 or i >= len(headers) for i in mapping.values())
    ):
        raise ValueError
    if (
        upload.convention == "split"
        and "amount" in mapping
        or upload.convention != "split"
        and ("debit" in mapping or "credit" in mapping)
    ):
        raise ValueError
    if (
        "currency" in suggest(headers)
        and mapping.get("currency") != suggest(headers)["currency"]
    ):
        raise ValueError
    categories = {
        (c.kind, c.name.casefold()): c.id for c in cats.values() if not c.archived
    }
    rows = []
    for number, row in enumerate(raw, 2):
        edits = upload.edits.get(number, {})
        fields = {
            key: edits.get(key, row[index]).strip() for key, index in mapping.items()
        }
        fields.setdefault("category", edits.get("category", "").strip())
        result = {"number": number, "fields": fields, "flags": []}
        try:
            result["entry"], result["flags"] = normalize(
                fields, upload, account, categories, today
            )
            result["kind"] = result["entry"]["kind"]
            if (
                fields["category"].casefold() not in ("", "uncategorized")
                and result["entry"]["category"] is None
            ):
                del result["entry"]
                raise ValueError("Unknown category for this type")
        except ValueError as exc:
            result["error"] = str(exc)
            result["code"] = re.sub(r"[^A-Z0-9]+", "_", str(exc).upper()).strip("_")
        rows.append(result)
    return rows


def duplicates(rows, existing):
    references = set()
    fingerprints = set()

    def seen(item):
        ref = item["external_id"]
        fingerprint = (
            item["date"],
            item["kind"],
            item["amount"],
            " ".join(item["description"].casefold().split()),
        )
        conflict = fingerprint in fingerprints or (ref and ref.casefold() in references)
        if ref:
            references.add(ref.casefold())
        fingerprints.add(fingerprint)
        return conflict

    for item in existing:
        seen(item)
    for row in rows:
        if "entry" in row and seen(row["entry"]):
            row["flags"].append("Possible duplicate")


def review_token(rows):
    return hashlib.sha256(
        json.dumps(rows, default=str, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()
