from collections import defaultdict
from datetime import timedelta

from app.ledger.service import net_expenses
from app.planning.service import ZERO, cash, shift


def occurrence(anchor, frequency, n):
    if frequency == "weekly":
        return anchor + timedelta(weeks=n)
    return shift(anchor, n * {"monthly": 1, "quarterly": 3, "yearly": 12}[frequency])


def next_due(bill, handled):
    for n in range(len(handled) + 1):
        due = occurrence(bill.anchor, bill.frequency, n)
        if bill.until and due > bill.until:
            return None
        if due not in handled:
            return due


def status(amount, spent, prefs):
    if not amount:
        return {
            "amount": None,
            "spent": spent,
            "remaining": None,
            "over": None,
            "percent": None,
            "status": "Unbudgeted",
        }
    pct = spent * 100 / amount
    label = (
        "Overspent"
        if pct > 100
        else "Budget reached"
        if pct == 100
        else "Near limit"
        if pct >= prefs.near
        else "Approaching limit"
        if pct >= prefs.early
        else "Within budget"
    )
    return {
        "amount": amount,
        "spent": spent,
        "remaining": amount - spent,
        "over": max(ZERO, spent - amount),
        "percent": cash(pct),
        "status": label,
    }


def economic(t):
    if t.kind == "expense":
        return net_expenses(t.amount, t.principal or ZERO)
    if t.kind == "refund":
        return -t.amount
    return ZERO


def report(month, today, amount, limits, names, entries, prefs, linked, planned):
    end = shift(month, 1) - timedelta(days=1)
    elapsed = max(0, (min(today, end) - month).days + 1)
    days = max(0, (end - max(month, today)).days + 1)
    previous = shift(month, -1)
    comparison_end = (
        shift(min(today, end), -1)
        if month <= today <= end
        else month - timedelta(days=1)
    )
    totals = defaultdict(lambda: ZERO)
    prior = defaultdict(lambda: ZERO)
    daily = defaultdict(lambda: ZERO)
    counts = defaultdict(int)
    variable = []
    for t in entries:
        if t.kind not in ("expense", "refund"):
            continue
        value = economic(t)
        if month <= t.date <= end:
            totals[t.category] += value
            counts[t.category] += 1
            daily[t.date] += value
            if value > 0 and t.id not in linked:
                variable.append((t.date, value))
        elif previous <= t.date <= comparison_end:
            prior[t.category] += value
    spent = sum(totals.values(), ZERO)
    summary = status(amount, spent, prefs)
    rows = []
    for key in totals.keys() | limits.keys():
        rows.append(
            dict(
                id=key,
                name=names.get(key, "Uncategorized"),
                count=counts[key],
                increase=totals[key] - prior[key] if key in prior and elapsed else None,
                **status(limits.get(key), totals[key], prefs),
            )
        )
    rows.sort(
        key=lambda x: (x["amount"] is not None, x["percent"] or ZERO, x["name"]),
        reverse=True,
    )
    projection = None
    base = sum((v for _, v in variable), ZERO)
    coverage = len({d for d, _ in variable})
    reason = "Available only for the open month."
    if month <= today <= end:
        reason = "Need 7 elapsed days and spending on 3 distinct non-bill days."
        if elapsed >= 7 and coverage >= 3:
            if max(v for _, v in variable) * 2 > base:
                reason = "One expense dominates the sample."
            else:
                projection = cash(
                    spent + planned + base * (end.day - elapsed) / elapsed
                )
                reason = "Actual net + outstanding scheduled bills + unlinked daily purchases × days after today."
    return dict(
        **summary,
        month=month,
        end=end,
        rows=rows,
        attention=sum(r["status"] not in ("Within budget", "Unbudgeted") for r in rows),
        daily=[
            {
                "day": d,
                "actual": sum((v for k, v in daily.items() if k <= d), ZERO),
                "plan": cash(amount * d.day / end.day) if amount else None,
            }
            for d in (month + timedelta(days=i) for i in range(elapsed))
        ],
        allowance=cash(max(ZERO, amount - spent) / days) if days and amount else None,
        pace=cash(spent / elapsed) if elapsed and daily else None,
        unallocated=amount - sum(limits.values(), ZERO) if amount else None,
        unbudgeted=sum((v for k, v in totals.items() if k not in limits), ZERO),
        previous=sum(prior.values(), ZERO) if elapsed and prior else None,
        comparison_end=comparison_end,
        projection=projection,
        expected=amount - projection if amount and projection is not None else None,
        estimated_over=max(ZERO, projection - amount)
        if amount and projection is not None
        else None,
        reason=reason,
        coverage=coverage,
        elapsed=elapsed,
        planned=planned,
    )


def inr(amount):
    whole, fraction = f"{amount:.2f}".split(".")
    groups = [whole[-3:]]
    prefix = whole[:-3]
    while prefix:
        groups.append(prefix[-2:])
        prefix = prefix[:-2]
    return ",".join(reversed(groups)) + "." + fraction


def risks(r, prefs, plans, bills):
    result = {}

    def add(key, msg, path="/budgets"):
        result[key] = (msg, path)

    if prefs.budget:
        for row in [r, *r["rows"]]:
            level = row["status"]
            if level in ("Unbudgeted", "Within budget"):
                continue
            name = row.get("name", "Monthly")
            extra = f" · ₹{inr(row['over'])} over" if row["over"] else ""
            add(
                f"{r['month']}:{row.get('id')}:{level}",
                f"{name} · {level} · {row['percent']}% used{extra}",
            )
        if r["estimated_over"] and not r["over"]:
            add(
                f"pace:{r['month']}",
                f"At this pace you may exceed your budget by ₹{inr(r['estimated_over'])}.",
            )
    if prefs.payments:
        for group, items, path in [
            ("EMI", plans["loans"], "/loans"),
            ("Bill", bills, "/budgets?tab=Bills"),
        ]:
            for b in items:
                due = b["due"]
                if b["archived"] or b.get("paused") or not due:
                    continue
                delta = (due - plans["today"]).days
                if delta <= b.get("reminder", 7):
                    state = "overdue" if delta < 0 else "due"
                    add(
                        f"{group}:{b['id']}:{due}:{state}",
                        f"{group} {state} · {b['name']} · {due:%d/%m/%Y}",
                        path,
                    )
    if prefs.planning:
        for g in plans["goals"]:
            if not g["archived"] and g["status"] == "Behind schedule":
                add(f"goal:{g['id']}", g["name"] + " · Behind schedule", "/savings")
        if plans["reserve"] and (plans["reserve"]["gap"] or ZERO) > 0:
            add("reserve", "Emergency reserve below target", "/savings")
    return result
