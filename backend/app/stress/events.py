"""Map dated shocks to anniversary cycles without mutating user records."""

from types import SimpleNamespace

from app.planning.service import ZERO, cash, loan_summary, shift


class InvalidShock(ValueError):
    """Only static, public explanations may be used."""


def cycle(today, d):
    n = (d.year - today.year) * 12 + d.month - today.month
    return n - int(d < shift(today, n))


def effects(events, c, horizon):
    day = c["today"]
    v = c["values"]
    rows = [
        {
            "income": v["income"],
            "extra": ZERO,
            "debt": ZERO,
            "interest": ZERO,
            "once": ZERO,
            "refund": ZERO,
            "bonus": ZERO,
            "markers": [],
            "lumps": [],
            "loss": False,
        }
        for _ in range(horizon)
    ]
    occupied = set()
    end = 0
    for e in sorted(events, key=lambda e: e.start):
        start = cycle(day, e.start)
        if not 0 <= start < horizon:
            raise InvalidShock(
                "Choose a start within the projection, from today onward."
            )
        stop = start + e.months if e.months else horizon + 1
        end = max(end, stop)
        rows[start]["markers"].append(e.name + " begins")
        if stop < horizon:
            rows[stop]["markers"].append(
                e.name
                + (" · income resumes" if e.kind in ("job", "salary") else " ends")
            )
        if e.once:
            rows[start]["once"] += e.once
            rows[start]["lumps"].append((e.start, -e.once))
        rows[start]["bonus"] += e.severance
        if e.received:
            i = cycle(day, e.received)
            if i < horizon:
                r = rows[i]
                r["refund"] += e.refund
                r["lumps"].append((e.received, e.refund))
                r["markers"].append("Insurance received")
            if e.refund > e.once + e.recurring * min(e.months, max(0, i - start)):
                raise InvalidShock(
                    "Reimbursement cannot exceed medical costs already incurred at that date."
                )
        schedule = []
        if e.principal:
            loan = SimpleNamespace(
                opening=e.principal,
                principal=e.principal,
                rate=e.rate,
                remaining=e.months,
                tenure=e.months,
                start=e.start,
            )
            schedule = loan_summary(loan, [])["schedule"]
        source = e.source if e.source is not None else rows[start]["income"]
        if e.kind == "job":
            if source > rows[start]["income"]:
                raise InvalidShock("Affected income exceeds the recurring income.")
            if e.resumed is not None:
                delta = e.resumed - rows[start]["income"]
                for r in rows[stop:]:
                    r["income"] += delta
        if e.kind == "rent" and e.current > v["essential"]:
            raise InvalidShock(
                "Existing rent must already be included in essential expenses."
            )
        for n in range(start, min(stop, horizon)):
            r = rows[n]
            key = (n, e.kind, e.name.casefold())
            if key in occupied:
                raise InvalidShock(
                    "Overlapping events of the same type need distinct names."
                )
            occupied.add(key)
            if e.kind in ("job", "salary") or e.income:
                if r["loss"]:
                    raise InvalidShock(
                        "Use a single income change per month. Combine overlapping reductions in one custom event."
                    )
                r["loss"] = True
                if e.kind == "job":
                    r["income"] += e.replacement - cash(source * e.percent / 100)
                elif e.kind == "salary":
                    r["income"] -= e.fixed or cash(r["income"] * e.percent / 100)
                else:
                    r["income"] += e.income
            r["extra"] += e.recurring
            if e.kind == "rent":
                r["extra"] += e.fixed or cash(e.current * e.percent / 100)
            if schedule:
                if n - start < len(schedule):
                    item = schedule[n - start]
                    r["debt"] += item["amount"]
                    r["interest"] += item["interest"]
            else:
                r["debt"] += e.debt
    for r in rows:
        if (
            r["income"] < 0
            or r["extra"] + v["essential"] < 0
            or r["debt"] + c["estimated"] < 0
        ):
            raise InvalidShock(
                "Changes cannot make income or living costs negative, or remove tracked debt."
            )
    return rows, end
