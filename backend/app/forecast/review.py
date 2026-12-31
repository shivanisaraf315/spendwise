"""Review suggestions based on strictly earlier activity."""

from collections import defaultdict, deque
from decimal import Decimal
from statistics import median

from app.analytics.service import month
from app.budgets.service import economic
from app.planning.service import ZERO, cash


def unusual(value, prior, low=False):
    typical = median(prior)
    deviation = median([abs(v - typical) for v in prior])
    distance = typical - value if low else value - typical
    return distance > max(Decimal("4.4478") * deviation, abs(typical) / 2)


def review(entries, names, today):
    flags = []
    seen = set()
    samples = defaultdict(lambda: deque(maxlen=100))
    totals = defaultdict(lambda: defaultdict(lambda: ZERO))
    counts = defaultdict(lambda: defaultdict(int))

    def flag(label, d, name, value, prior, unit="INR"):
        flags.append(
            {
                "label": label,
                "date": d,
                "name": name,
                "actual": value,
                "typical": cash(median(prior)),
                "samples": len(prior),
                "unit": unit,
            }
        )

    for t in sorted(entries, key=lambda t: (t.date, str(t.id))):
        if t.kind not in ("income", "expense", "refund") or t.interest is not None:
            continue
        income = t.kind == "income"
        key = (income, t.category)
        day = month(t.date)
        value = t.amount if income else economic(t)
        totals[key][day] += value
        if t.kind == "refund":
            continue
        counts[key][day] += 1
        prior = samples[key]
        if len(prior) >= 10 and t.date >= month(today, -6):
            name = names.get(t.category, "Uncategorized")
            if unusual(value, prior, income):
                flag(
                    "Smaller income" if income else "Large expense",
                    t.date,
                    name,
                    value,
                    prior,
                )
            signature = (
                t.date,
                t.account,
                t.category,
                t.kind,
                t.amount,
                t.description.strip().casefold(),
            )
            if signature in seen and signature[-1]:
                flag("Possible duplicate", t.date, name, value, prior)
        seen.add(
            (
                t.date,
                t.account,
                t.category,
                t.kind,
                t.amount,
                t.description.strip().casefold(),
            )
        )
        prior.append(value)
    for (income, cat), series in totals.items():
        freq = counts[income, cat]
        for offset in (-3, -2, -1):
            d = month(today, offset)
            if d not in series:
                continue
            dates = [month(d, -i) for i in range(1, 7) if month(d, -i) in series]
            if len(dates) < 3 or sum(freq[k] for k in dates) < 10:
                continue
            name = names.get(cat, "Uncategorized")
            baseline = [series[k] for k in dates]
            if unusual(series[d], baseline, income):
                flag(
                    "Monthly income drop" if income else "Category spending spike",
                    d,
                    name,
                    series[d],
                    baseline,
                )
            if not income and unusual(freq[d], [freq[k] for k in dates]):
                flag(
                    "Higher purchase frequency",
                    d,
                    name,
                    freq[d],
                    [Decimal(freq[k]) for k in dates],
                    "count",
                )
    return sorted(flags, key=lambda x: x["date"], reverse=True)[:30]
