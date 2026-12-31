from collections import defaultdict
from types import SimpleNamespace

from app.analytics.service import ratio
from app.planning.service import ZERO, cash, loan_summary, shift

from .decisions import decide
from .projection import monthly, protection, rank, recurring, released, sustainability


def terms(p, method, price):
    down = price if method == "cash" else p.down if method == "split" else ZERO
    principal = price - down
    fee = ZERO if method == "cash" else p.fee
    schedule = []
    if principal:
        loan = SimpleNamespace(
            opening=principal,
            principal=principal,
            remaining=p.term,
            tenure=p.term,
            rate=p.rate,
            start=shift(p.planned, 1),
        )
        schedule = loan_summary(loan, [])["schedule"]
        for i, row in enumerate(schedule, 1):
            row["date"] = shift(p.planned, i)
    interest = sum((row["interest"] for row in schedule), ZERO)
    return {
        "method": method,
        "principal": principal,
        "down": down,
        "fee": fee,
        "upfront": down + fee + p.charges,
        "interest": interest,
        "cost": price + interest + fee + p.charges,
        "emi": schedule[0]["amount"] if schedule else ZERO,
        "schedule": schedule,
    }


def coverage(funds, cost):
    return cash(max(ZERO, funds) / cost) if cost > 0 else None


def prepare(p, s):
    today = s["today"]
    if not today <= p.planned <= shift(today, p.horizon):
        raise ValueError
    account = next((a for a in s["accounts"] if a["id"] == p.account), None)
    goal = next((g for g in s["goals"] if g["id"] == p.goal), None)
    if p.account and not account or p.goal and not goal:
        raise LookupError
    return prepare_plan(p.overrides, s, account, goal)


def prepare_plan(overrides, s, account=None, goal=None):
    """Common read-only assumptions for Decision Lab projections."""
    today = s["today"]
    values = s["values"].copy()
    sources = s["sources"].copy()
    for key, value in overrides.model_dump(exclude_none=True).items():
        if key == "liquid" and s["accounts"]:
            raise ValueError
        if key == "debt" and value < s["tracked"]:
            raise ValueError
        values[key] = value
        sources[key] = "Your estimate"
    missing = [
        k
        for k, v in values.items()
        if v is None and not (k == "reserve" and values["months"])
    ]
    context = {
        "values": values,
        "sources": sources,
        "missing": missing,
        "warnings": list(s["warnings"]),
        "today": today,
    }
    if missing:
        return context
    if any(
        v in ("Your estimate", "Profile estimate", "Reserve estimate")
        for v in sources.values()
    ):
        context["warnings"].append(
            "The assessment uses estimates. Confirm they reflect recurring cash flows."
        )
    cost = values["essential"] + values["debt"]
    target = values["reserve"]
    if target is None or (overrides.months is not None and overrides.reserve is None):
        target = cost * values["months"]
    if s["fixed"] and overrides.reserve is None:
        target = max(target, s["values"]["reserve"])
    floor = max(target, s["designated"])
    linked = goal["allocated"] if goal else ZERO
    free = values["liquid"] - s["cards"] - s["allocated"]
    monthly = (
        values["income"]
        - values["essential"]
        - values["discretionary"]
        - values["debt"]
    )
    goal_rate = sum((min(g["gap"], g["monthly"]) for g in s["goals"]), ZERO)
    actual = s.get("actual")
    if actual:
        context["bridge"] = {
            "income": values["income"] - actual["income"],
            "expenses": actual["expenses"]
            - values["essential"]
            - values["discretionary"],
            "difference": monthly - actual["surplus"],
        }
    context.update(
        floor=floor,
        target=target,
        designated=s["designated"],
        tracked=s["tracked"],
        estimated=values["debt"] - s["tracked"],
        releases=s.get("releases", []),
        actual=s.get("actual"),
        cards=s["cards"],
        allocated=s["allocated"],
        variable=not s["fixed"]
        and (
            values["reserve"] is None
            or (overrides.months is not None and overrides.reserve is None)
        ),
        linked=linked,
        free=free - floor,
        available=free - floor + linked,
        coverage=coverage(min(s["designated"], free), cost),
        potential=coverage(free, cost),
        obligations=cost,
        disposable=monthly,
        capacity=monthly - goal_rate,
        goal_rate=goal_rate,
        account=account["balance"] if account else None,
        dti=ratio(values["debt"], values["income"]),
    )
    return context


def timeline(p, s, c):
    # Net recurring flows settle on monthly anniversaries. Tracked debits keep their dates.
    v = c["values"]
    day = s["today"]
    events = defaultdict(lambda: ZERO)
    for due, amount in s["dated"]:
        events[max(day, due)] -= amount
    flow = c["disposable"] + s["tracked"]
    other = [g for g in s["goals"] if g["id"] != p.goal]
    linked = next((g for g in s["goals"] if g["id"] == p.goal), None)
    months = p.horizon + (p.term or 0)
    balances = {}
    for n in range(months + 1):
        d = shift(day, n)
        events[d] += flow if n else ZERO
        reserved = sum(
            (g["allocated"] + min(g["gap"], n * g["monthly"]) for g in other), ZERO
        )
        linked_amount = (
            linked["allocated"] + min(linked["gap"], n * linked["monthly"])
            if linked
            else ZERO
        )
        balances[d] = (reserved, linked_amount)
    balance = v["liquid"] - s["cards"]
    points = []
    for d, amount in sorted(events.items()):
        if d > shift(day, months):
            break
        balance += amount
        if d in balances:
            reserved, linked_amount = balances[d]
        points.append((d, balance, reserved, linked_amount))
    return points


def project(p, c, points, quote, day, details=False):
    schedule = quote["schedule"]
    end = max(shift(c["today"], p.horizon), shift(day, len(schedule)))
    events = {
        d: (balance, reserved, linked)
        for d, balance, reserved, linked in points
        if d <= end
    }
    payments = {shift(day, n): r["amount"] for n, r in enumerate(schedule, 1)}
    spent = ZERO
    extra = quote["emi"] * c["values"]["months"]
    payoff = shift(day, len(schedule))
    minimum = None
    goal_risk = False
    path = []
    for d in sorted(set(events) | set(payments) | {day, end}):
        if d in events:
            balance, reserved, linked = events[d]
        if d < day:
            if details:
                path.append(
                    {
                        "date": d,
                        "balance": balance,
                        "headroom": balance - reserved - linked - protection(c, d),
                    }
                )
            continue
        if d == day:
            spent = quote["upfront"]
            initial = balance - spent
            accessible = linked
        spent += payments.get(d, ZERO)
        # Only release earmarks up to amounts actually spent on the linked purchase.
        protected = reserved + max(ZERO, accessible - spent)
        floor = protection(c, d) + (extra if schedule and d < payoff else ZERO)
        room = balance - spent - protected - floor
        if d == day:
            after = balance - spent - protected
            upfront_room = room
            required = floor
        minimum = room if minimum is None else min(room, minimum)
        goal_risk |= bool(reserved and balance - spent - floor < reserved)
        if details:
            path.append({"date": d, "balance": balance - spent, "headroom": room})
    account_gap = (
        max(ZERO, quote["upfront"] - max(ZERO, c["account"]))
        if c["account"] is not None
        else ZERO
    )
    return {
        "gap": max(ZERO, -minimum, account_gap),
        "account_gap": account_gap,
        "minimum": minimum,
        "goal_risk": goal_risk,
        "post": initial,
        "coverage": coverage(after, c["obligations"] - released(c, day) + quote["emi"]),
        "designated_coverage": coverage(
            min(after, c["designated"]),
            c["obligations"] - released(c, day) + quote["emi"],
        ),
        "unprotected": upfront_room,
        "required": required,
        "shortfall": max(ZERO, required - after),
        "designated_gap": max(ZERO, required - min(c["designated"], max(ZERO, after))),
        "immediate": upfront_room >= 0 and not account_gap,
        "linked_upfront": min(accessible, quote["upfront"]),
        "linked_future": max(ZERO, min(accessible, quote["cost"]) - quote["upfront"]),
        "linked_left": max(ZERO, accessible - quote["cost"]),
        "extra": extra,
        "end": end,
        "linked_at_purchase": accessible,
        "linked_used": min(accessible, quote["cost"]),
        "funding": max(ZERO, quote["cost"] - accessible),
        "path": path,
    }


def evaluate(p, s):
    c = prepare(p, s)
    if c["missing"]:
        return {
            "context": c,
            "options": [],
            "verdict": "Insufficient financial information",
            "reasons": ["Missing inputs cannot be treated as zero."],
            "risks": ["Affordability and a safe date cannot be verified."],
            "actions": [
                "Enter the missing estimates, including explicit zeros where appropriate, or complete your records."
            ],
        }
    points = timeline(p, s, c)
    c["projection"] = monthly(p, c, s, points)
    methods = ["cash"]
    if p.term:
        methods.append("emi")
    if p.down:
        methods.append("split")
    options = []
    for method in methods:
        quote = terms(p, method, p.price)
        result = project(p, c, points, quote, p.planned, True)
        paid = quote["emi"]
        sustainability(p, c, s, quote, result)
        delays = [
            g["name"]
            for g in s["goals"]
            if g["id"] != p.goal
            and g["gap"]
            and (
                g["status"] == "Behind schedule"
                or result["goal_risk"]
                or result["after_goals"] < 0
            )
        ]
        earliest = sustainable = later = wait = None
        candidates = {row["date"]: i for i, row in enumerate(c["projection"])}
        candidates.setdefault(p.planned, None)
        for day in sorted(candidates):
            check = result if day == p.planned else project(p, c, points, quote, day)
            if method == p.method and candidates[day] is not None:
                c["projection"][candidates[day]]["gap"] = check["gap"]
            if check["gap"]:
                continue
            if earliest is None:
                earliest = day
            if day > p.planned and later is None and result["gap"]:
                later = day
                wait = candidates[day]
            if sustainable is None:
                future, goals, _ = recurring(p, c, s, quote, day)
                if future >= goals and all(
                    c["disposable"] + released(c, shift(day, i))
                    >= r["amount"] + recurring(p, c, s, quote, shift(day, i))[1]
                    for i, r in enumerate(quote["schedule"])
                ):
                    sustainable = day
        result.update(quote)
        result.update(
            sustainable=sustainable,
            delays=delays,
            earliest=earliest,
            wait=wait,
            later=later,
            dti=ratio(result["debt"] + paid, c["values"]["income"]),
        )
        result.update(decide(result, p, c))
        options.append(result)
    rank(options)
    # A cash purchase reduces every subsequent balance by its price.
    cash_option = options[0]
    limit = (
        p.price
        + cash_option["minimum"]
        + max(ZERO, cash_option["linked_at_purchase"] - cash_option["cost"])
    )
    if (
        cash_option["minimum"] < 0
        and cash_option["linked_at_purchase"] >= cash_option["cost"]
    ):
        limit = ZERO
    if c["account"] is not None:
        limit = min(limit, c["account"] - p.charges)
    c["cash_limit"] = max(ZERO, limit)
    return {"context": c, "options": options}
