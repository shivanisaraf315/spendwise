import json
from datetime import datetime
from hashlib import sha256
from threading import BoundedSemaphore
from typing import Literal
from zoneinfo import ZoneInfo

from app.forecast.repository import snapshot
from app.identity.authentication import Owner
from app.ledger.repository import repository
from app.ledger.tables import accounts, categories, transactions
from app.planning.repository import overview, today
from app.planning.routes import encode
from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy import func, select

from .export import csv_bytes, pdf_bytes
from .service import (
    DAY,
    LEDGER,
    TITLES,
    Options,
    budget_tables,
    check,
    dates,
    highlights,
    ledger,
    plans,
)

router = APIRouter(prefix="/api/v1/reports", tags=["Reports"])
slots = BoundedSemaphore(3)


@router.get("/options")
def choices(request: Request, owner: Owner):
    with repository(request, owner, read_only=True) as repo:

        def options(t):
            return [
                {"id": r.id, "name": r.name, "kind": r.kind}
                for r in sorted(repo.rows(t).values(), key=lambda x: x.name)
            ]

        return {
            "today": today(repo),
            "accounts": options(accounts),
            "categories": options(categories),
        }


class ReportSnapshot:
    """Share owner reads across planning and forecasting within one transaction."""

    def __init__(self, repo, bank, cats, postings):
        self.conn, self.uid, self.timezone = repo.conn, repo.uid, repo.timezone
        self._tables = {accounts: bank, categories: cats}
        self._read = repo.rows
        self._postings = postings

    def rows(self, table):
        if table not in self._tables:
            self._tables[table] = self._read(table)
        return self._tables[table]

    def entries(self):
        return self._postings


def build(repo, o):
    day = today(repo)
    start, end, a, b = dates(o, day)
    sections = set(o.sections)
    check(len(sections) == len(o.sections))
    check(not (o.accounts or o.categories or o.kind != "all") or sections & LEDGER)
    check(not o.compare_start or "summary" in sections)
    check(o.status == "all" or sections & {"goals", "loans"})
    bank = repo.rows(accounts)
    cats = repo.rows(categories)
    check(set(o.accounts) <= bank.keys() and set(o.categories) <= cats.keys())
    if (
        repo.conn.scalar(
            select(func.count())
            .select_from(transactions)
            .where(transactions.c.uid == repo.uid, ~transactions.c.archived)
        )
        > 25000
    ):
        raise HTTPException(413)
    entries = sorted(repo.entries(), key=lambda t: (t.date, t.created_at, str(t.id)))
    title = TITLES[o.sections[0]] if len(sections) == 1 else "Custom Report"
    scope = []
    cards = {}
    blocks = []
    count = None
    if sections & LEDGER:
        cards, blocks, count = ledger(o, bank, cats, entries, (start, end, a, b))
        scope.append(
            f"Recorded activity: {count} matches. Accounts: "
            + (", ".join(bank[k].name for k in o.accounts) or "all")
            + ". Categories: "
            + (", ".join(cats[k].name for k in o.categories) or "all")
            + ". Type: "
            + o.kind
            + "."
        )
    if (
        "summary" in sections
        and "budget" not in sections
        and not (o.accounts or o.categories or o.kind != "all")
        and start.day == 1
        and start.month == end.month
        and start.year == end.year
        and (end == day or (end + DAY).day == 1)
    ):
        monthly = budget_tables(repo, cats, entries, start, end, day)[0]
        if monthly["rows"] and monthly["rows"][0][1] is not None:
            monthly["note"] = (
                "All accounts for the selected month. Used = net spending / budget."
            )
            blocks.append(monthly)
    if "budget" in sections:
        scope.append("Budgets use whole selected months across all accounts.")
        blocks += budget_tables(repo, cats, entries, start, end, day)
    if (
        "summary" in sections
        and end == day
        and not o.accounts
        and "position" not in sections
    ):
        sections.add("position")
        o = o.model_copy(update={"sections": [*o.sections, "position"]})
    if sections & {"loans", "goals", "position", "forecast"}:
        repo = ReportSnapshot(repo, bank, cats, entries)
        p = snapshot(repo) if "forecast" in sections else overview(repo)
        if sections & {"goals", "loans", "position"}:
            scope.append(
                "Current snapshot as of "
                + day.strftime("%d/%m/%Y")
                + ". Goals and loans: "
                + o.status
                + ". Position uses all active accounts and outstanding loans."
            )
        if "forecast" in sections:
            scope.append(f"Projections: next {o.horizon} full months, all accounts.")
        blocks += plans(o, p, bank, entries)
    if not cards:
        cards = highlights(blocks)
    if sum(len(t["rows"]) for t in blocks) > 30000:
        raise HTTPException(413)
    if not sections & (LEDGER | {"budget"}):
        start = end = day
    coverage = (
        "Current snapshot"
        if not sections & (LEDGER | {"budget"})
        else "No matching activity"
        if count == 0
        else "Partial period through today"
        if end == day
        else "Recorded coverage only"
    )
    return {
        "title": title,
        "start": start,
        "end": end,
        "coverage": coverage,
        "scope": " ".join(scope),
        "cards": cards,
        "tables": blocks,
        "generated": datetime.now(ZoneInfo(repo.timezone)).strftime(
            "%d/%m/%Y %H:%M %Z"
        ),
    }


def present(doc, o, fmt):
    version = sha256(
        json.dumps(
            {k: v for k, v in doc.items() if k != "generated"},
            default=str,
            ensure_ascii=False,
        ).encode()
    ).hexdigest()
    if (fmt != "preview" or o.page > 1 or o.version) and o.version != version:
        raise HTTPException(409)
    if fmt == "preview":
        tables = []
        for t in doc["tables"]:
            n = len(t["rows"])
            page = min(o.page, max(1, (n + 49) // 50))
            tables.append(
                {
                    **t,
                    "total": n,
                    "page": page,
                    "rows": t["rows"][(page - 1) * 50 : page * 50],
                }
            )
        return encode({**doc, "version": version, "tables": tables})
    data = pdf_bytes(doc) if fmt == "pdf" else csv_bytes(doc)
    filename = (
        "SpendWise_"
        + doc["title"].replace(" ", "_")
        + "_"
        + doc["start"].isoformat()
        + "_"
        + doc["end"].isoformat()
        + "."
        + fmt
    )
    return Response(
        data,
        media_type="application/pdf" if fmt == "pdf" else "text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/{fmt}")
def generate(
    fmt: Literal["preview", "pdf", "csv"], o: Options, request: Request, owner: Owner
):
    if not slots.acquire(blocking=False):
        raise HTTPException(429)
    try:
        with repository(request, owner, read_only=True) as repo:
            doc = build(repo, o)
        return present(doc, o, fmt)
    finally:
        slots.release()
