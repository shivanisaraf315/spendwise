from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.ledger.service import calculate, net_expenses

DAY = timedelta(days=1)
ZERO = Decimal("0.00")


def month(d, offset=0):
    year, index = divmod(d.year * 12 + d.month - 1 + offset, 12)
    return date(year, index + 1, 1)


def dates(period, today, start, end):
    if period == "all":
        return date.min, today, date.min
    if period == "custom":
        if not start or not end or end > today or start > end:
            raise ValueError
        prior = start.toordinal() - (end - start).days - 1
        return start, end, date.fromordinal(max(1, prior))
    if period == "last":
        return month(today, -1), month(today) - DAY, month(today, -2)
    months = {"month": 1, "three": 3, "six": 6, "year": today.month}[period]
    start = month(today, 1 - months)
    return start, today, month(start, -months)


def ratio(num, den):
    if den <= 0:
        return None
    return (num * 100 / den).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def position(bank, balances, on, account):
    values = {
        k: v
        for k, v in balances.items()
        if bank[k].as_of <= on and (not account or account == k)
    }
    assets = sum((v for k, v in values.items() if bank[k].kind != "credit"), ZERO)
    cards = [v for k, v in values.items() if bank[k].kind == "credit"]
    debt = sum((max(v, ZERO) for v in cards), ZERO)
    return (
        {"assets": assets, "debt": debt, "net": assets - sum(cards, ZERO)}
        if values
        else dict.fromkeys(("assets", "debt", "net"))
    )


def metrics(bank, rows, start, end, account, category):
    balances, totals = calculate(
        bank, rows, start, end, account=account, category=category
    )
    totals["rate"] = ratio(totals["surplus"], totals["income"])
    totals.update(position(bank, balances, end, account))
    return balances, totals


def daily_summary(daily, start, end):
    records = {
        d.date: net_expenses(d.expenses, d.refunds).quantize(ZERO) for d in daily
    }
    observed = {day: amount for day, amount in records.items() if start <= day <= end}
    peak = max(observed, key=observed.get, default=None)
    avg = (
        (sum(observed.values(), ZERO) / len(observed)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        if observed
        else None
    )
    # Compare only the selected part of the last calendar month to its counterpart.
    first = max(start, month(end))
    last_prior = month(end) - DAY
    prior_end = (
        last_prior
        if end.day == monthrange(end.year, end.month)[1]
        else last_prior.replace(day=min(last_prior.day, end.day))
    )
    change = None
    if first.day <= prior_end.day:
        prior_start = prior_end.replace(day=first.day)
        current = [v for d, v in observed.items() if first <= d <= end]
        past = [v for d, v in records.items() if prior_start <= d <= prior_end]
        if current and past:
            difference = sum(current, ZERO) - sum(past, ZERO)
            change = {
                "start": first,
                "end": end,
                "prior_start": prior_start,
                "prior_end": prior_end,
                "amount": difference,
                "percent": ratio(difference, sum(past, ZERO)),
            }
    return {
        "daily": observed,
        "average": avg,
        "highest": peak if peak and observed[peak] > 0 else None,
        "monthly_change": change,
    }


def report(bank, cats, rows, recent, period, bounds, account, category, daily):
    start, end, previous = bounds
    if period == "all":
        start = min(
            [end]
            + [a.as_of for a in bank.values() if not account or account == a.id]
            + [r.first for r in rows]
        )
    current = [
        r for r in rows if r.date >= start and (not category or r.category == category)
    ]
    prior = [
        r
        for r in rows
        if previous <= r.date < start and (not category or r.category == category)
    ]
    balances, totals = metrics(bank, rows, start, end, account, category)
    comparison = None
    if prior and current and period != "all":
        comparison = metrics(bank, rows, previous, start - DAY, account, category)[1]
    changes = {
        key: value - comparison[key]
        for key, value in totals.items()
        if comparison and value is not None and comparison[key] is not None
    }
    spending = defaultdict(lambda: ZERO)
    for r in current:
        if r.kind in ("expense", "refund"):
            spending[r.category] += (
                r.amount - r.principal if r.kind == "expense" else -r.amount
            )
    breakdown = [
        {
            "id": key,
            "name": cats[key].name if key else "Uncategorized",
            "amount": amount,
            "share": ratio(amount, totals["expenses"]),
        }
        for key, amount in sorted(spending.items(), key=lambda pair: -pair[1])
    ]
    classified = defaultdict(lambda: ZERO)
    for key, amount in spending.items():
        label = cats[key].classification if key else None
        classified[label or "unclassified"] += amount
    series = []
    monthly = defaultdict(list)
    for r in rows:
        if r.date >= start:
            monthly[month(r.date)].append(r)
    running = calculate(bank, [r for r in rows if r.date < start])[0]
    cursor = month(start)
    while cursor <= end:
        last = min(
            end,
            date(cursor.year, cursor.month, monthrange(cursor.year, cursor.month)[1]),
        )
        group = monthly[cursor]
        month_balances, flows = calculate(
            bank, group, account=account, category=category
        )
        for k, a in bank.items():
            running[k] += month_balances[k] - a.opening
        flows["rate"] = ratio(flows["surplus"], flows["income"])
        flows.update(position(bank, running, last, account))
        if not any(not category or r.category == category for r in group):
            flows.update(
                dict.fromkeys(("income", "expenses", "refunds", "cash_flow", "surplus"))
            )
        series.append(
            dict(
                **flows,
                start=max(start, cursor),
                end=last,
                count=sum(
                    r.size for r in group if not category or r.category == category
                ),
                balances={
                    str(k): v
                    for k, v in running.items()
                    if bank[k].as_of <= last and (not account or k == account)
                },
            )
        )
        if last == end:
            break
        cursor = month(cursor, 1)
    observations = sum(r.size for r in prior if r.kind == "expense")
    peak = max((r.peak for r in current if r.kind == "expense"), default=ZERO)
    prior_peak = max((r.peak for r in prior if r.kind == "expense"), default=ZERO)
    return {
        **daily_summary(daily, start, end),
        "classified": dict(classified),
        "start": start,
        "end": end,
        "previous_start": previous if comparison else None,
        "previous_end": start - DAY if comparison else None,
        "summary": totals,
        "previous": comparison,
        "changes": changes,
        "partial": start.day != 1 or end.day != monthrange(end.year, end.month)[1],
        "count": sum(r.size for r in current),
        "first": min((r.first for r in current), default=None),
        "last": max((r.date for r in current), default=None),
        "series": series,
        "spending": breakdown,
        "recent": recent,
        "higher_purchase": {
            "amount": peak,
            "prior": prior_peak,
            "observations": observations,
        }
        if observations >= 3 and peak > prior_peak and comparison
        else None,
        "accounts": [
            {
                "id": k,
                "name": a.name,
                "kind": a.kind,
                "archived": a.archived,
                "balance": balances[k] if a.as_of <= end else None,
                "as_of": a.as_of,
            }
            for k, a in bank.items()
        ],
        "categories": [
            {"id": k, "name": c.name, "kind": c.kind} for k, c in cats.items()
        ],
    }
