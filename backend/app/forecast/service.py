from collections import defaultdict
from datetime import timedelta
from statistics import median

from app.analytics.service import month
from app.budgets.service import economic, occurrence
from app.planning.service import ZERO, cash, shift

from .models import fit
from .review import review


def schedule(plan, stop):
    handled = {(e.bill, e.due) for e in plan["events"]}
    items = []
    for b in plan["bills"]:
        i = 0
        while (due := occurrence(b.anchor, b.frequency, i)) < stop and (
            not b.until or due <= b.until
        ):
            if (b.id, due) not in handled:
                items.append(
                    {
                        "date": due,
                        "name": b.name,
                        "amount": b.amount,
                        "category": b.category,
                        "interest": ZERO,
                        "kind": "Bill",
                    }
                )
            i += 1
    for loan in plan["loans"]:
        if loan["archived"] or not loan["outstanding"] or not loan["due"]:
            continue
        rows = loan["schedule"]
        if not rows:
            rows = [
                {
                    "date": shift(loan["start"], loan["tenure"] - loan["count"] + i),
                    "amount": loan["emi"] if i else loan["due_amount"],
                    "interest": None,
                }
                for i in range(loan["count"])
            ]
        for p in rows:
            if p["date"] < stop:
                items.append(
                    {
                        "date": p["date"],
                        "amount": p["amount"],
                        "name": loan["name"],
                        "interest": p["interest"],
                        "kind": "EMI",
                    }
                )
    return sorted(items, key=lambda x: x["date"])


def history(plan, months, horizon):
    income = {}
    spent = {}
    variable = {}
    groups = defaultdict(dict)
    sources = defaultdict(dict)
    linked = {e.entry for e in plan["events"] if e.entry}
    # Match only when applying the current plan, never during model validation.
    recurring = defaultdict(lambda: defaultdict(lambda: ZERO))
    merchants = {
        (b.account, b.category, b.name.strip().casefold()) for b in plan["bills"]
    }
    for t in plan["entries"]:
        d = month(t.date)
        if d < months[0] or d > months[-1]:
            continue
        if t.kind == "income":
            income[d] = income.get(d, ZERO) + t.amount
            source = sources[t.account, t.category, t.description.strip().casefold()]
            source[d] = source.get(d, ZERO) + t.amount
        if t.kind not in ("expense", "refund"):
            continue
        net = economic(t)
        spent[d] = spent.get(d, ZERO) + net
        scheduled_purchase = (
            t.kind == "expense"
            and (t.account, t.category, t.description.strip().casefold()) in merchants
        )
        if scheduled_purchase and t.id not in linked and t.interest is None:
            recurring[t.account, t.category, t.description.strip().casefold()][d] += net
        base = (
            ZERO
            if t.id in linked
            or t.interest is not None
            or t.original in linked
            and t.original is not None
            else net
        )
        variable[d] = variable.get(d, ZERO) + base
        if t.interest is None:
            cat = groups[t.category]
            cat[d] = cat.get(d, ZERO) + base
    actual = [
        {
            "month": d,
            "income": income.get(d),
            "spent": spent.get(d),
            "variable": variable.get(d),
        }
        for d in months
    ]
    overlap = defaultdict(lambda: ZERO)
    for (_, category, _), values in recurring.items():
        recent = [values[d] for d in months[-3:]]
        if all(recent):
            overlap[category] += median(recent)
    stable = ZERO
    for source in sources.values():
        recent = [source.get(d) for d in months[-3:]]
        if all(recent) and max(recent) <= min(recent) * 11 / 10:
            stable += median(recent)
    return (
        actual,
        fit([income.get(d) for d in months], horizon),
        fit([variable.get(d) for d in months], horizon),
        {k: fit([v.get(d) for d in months], horizon) for k, v in groups.items()},
        stable,
        overlap,
    )


def forecast(plan, horizon):
    today = plan["today"]
    months = [month(today, i) for i in range(-48, 0)]
    actual, inflows, expenses, categories, stable, overlap = history(
        plan, months, horizon
    )
    scheduled = schedule(plan, month(today, horizon + 1))
    closing = month(today, 1)
    bridge = (
        sum((p["amount"] for p in scheduled if p["date"] < closing), ZERO)
        + plan["card_due"]
    )
    liquid = plan["liquid"] - bridge if plan["has_cash"] else None
    opening = liquid
    reserve = plan["reserve"]
    designated = reserve["designated"] if reserve else ZERO
    target = reserve["required"] if reserve else None
    protected = plan["allocated"]
    goals = [
        {
            "name": g["name"],
            "gap": g["gap"],
            "monthly": g["monthly"],
            "deadline": g["deadline"],
            "eta": None,
            "planned": g["eta"],
        }
        for g in sorted(
            plan["goals"],
            key=lambda g: (
                {"high": 0, "medium": 1, "low": 2}[g["priority"]],
                g["deadline"],
            ),
        )
        if not g["archived"] and g["gap"] > 0
    ]
    rows = []
    alerts = []
    names = plan["names"]
    for i in range(horizon):
        d = month(today, i + 1)
        end = month(d, 1) - timedelta(days=1)
        items = [p for p in scheduled if d <= p["date"] <= end]
        bills = defaultdict(lambda: ZERO)
        emi = interest = ZERO
        for p in items:
            if p["kind"] == "Bill":
                bills[p["category"]] += p["amount"]
            else:
                emi += p["amount"]
                interest = (
                    interest + p["interest"]
                    if interest is not None and p["interest"] is not None
                    else None
                )
        budget = plan["budgets"].get(d)

        def warn(label, value, limit, end=end):
            if value is not None and limit is not None and value > limit:
                alerts.append(
                    {
                        "month": end,
                        "label": label,
                        "value": value,
                        "limit": limit,
                        "gap": value - limit,
                    }
                )

        for key, model in categories.items():
            value = model["values"][i]
            if value is None:
                continue
            value = max(ZERO, value - overlap[key]) + bills.get(key, ZERO)
            model.setdefault("total", []).append(value)
            if budget and plan["alerts"]:
                warn(
                    "Predicted excess · " + names.get(key, "Uncategorized"),
                    value,
                    plan["limits"].get((budget.id, key)),
                )
        total = sum(bills.values(), ZERO)
        base = expenses["values"][i]
        if base is not None:
            base = max(ZERO, base - sum(overlap.values(), ZERO))
        income = inflows["values"][i]
        outflow = base + total + emi if base is not None else None
        spent = (
            base + total + interest
            if base is not None and interest is not None
            else None
        )
        if budget and plan["alerts"]:
            warn("Predicted excess · Monthly budget", spent, budget.amount)
        flow = income - outflow if income is not None and outflow is not None else None
        if flow is not None and flow < 0:
            warn("Negative monthly flow", outflow, income)
        opening_balance = liquid
        liquid = liquid + flow if liquid is not None and flow is not None else None
        capacity = max(ZERO, flow) if flow is not None else None
        coverage = funded = allocated = None
        if liquid is not None:
            warn("Negative closing cash", ZERO, liquid)
            free = min(capacity, max(ZERO, liquid - protected - designated))
            if reserve:
                topup = min(
                    free,
                    reserve["monthly"],
                    max(ZERO, target - designated) if target else free,
                )
                designated += topup
                free -= topup
                funded = min(designated, max(ZERO, liquid - protected))
                warn("Reserve below target", target, funded)
                if reserve["outflows"]:
                    coverage = cash(funded / reserve["outflows"])
            allocated = ZERO
            for g in goals:
                contribution = min(g["monthly"], g["gap"], free)
                free -= contribution
                allocated += contribution
                protected += contribution
                g["gap"] -= contribution
                if not g["gap"] and not g["eta"]:
                    g["eta"] = shift(today, i + 1)
        prior = rows[-1] if rows else None
        rows.append(
            {
                "month": d,
                "income": income,
                "expenses": spent,
                "outflow": outflow,
                "flow": flow,
                "opening": opening_balance,
                "unscheduled": base,
                "interest": interest,
                "principal": emi - interest if interest is not None else None,
                "closing": liquid,
                "capacity": capacity,
                "change": capacity - prior["capacity"]
                if prior and capacity is not None
                else None,
                "income_change": income - prior["income"]
                if prior and income is not None
                else None,
                "outflow_change": outflow - prior["outflow"]
                if prior and outflow is not None
                else None,
                "goals": allocated,
                "reserve": funded,
                "coverage": coverage,
                "bills": total,
                "emi": emi,
                "budget": budget.amount if budget else None,
            }
        )
    for g in goals:
        g["delay"] = liquid is not None and (
            g["eta"] > g["deadline"]
            if g["eta"]
            else g["deadline"] < month(today, horizon + 1)
        )
    return {
        "today": today,
        "liquid": plan["liquid"] if plan["has_cash"] else None,
        "card": plan["card_due"],
        "bridge": bridge,
        "opening": opening,
        "history": actual,
        "income": inflows,
        "expense": expenses,
        "stable": stable or None,
        "overlap": sum(overlap.values(), ZERO),
        "months": rows,
        "categories": [
            {"name": names.get(k, "Uncategorized"), **v}
            for k, v in categories.items()
            if v["method"]
        ],
        "goals": goals,
        "scheduled": items_public(scheduled),
        "alerts": sorted(alerts, key=lambda a: a["gap"], reverse=True),
        "review": review(plan["entries"], names, today),
        "reserve_target": target,
    }


def items_public(items):
    return [{k: p[k] for k in ("date", "name", "amount", "kind")} for p in items]
