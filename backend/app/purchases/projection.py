"""Recurring affordability and monthly pre-purchase reconciliation."""

from app.planning.service import ZERO, shift


def released(c, day):
    return sum((amount for due, amount in c["releases"] if due <= day), ZERO)


def protection(c, day):
    if not c["variable"]:
        return c["floor"]
    return max(
        c["designated"], (c["obligations"] - released(c, day)) * c["values"]["months"]
    )


def recurring(p, c, s, quote, day):
    # Model scheduled contracts as recurring until the final debit has settled.
    elapsed = (day.year - c["today"].year) * 12 + day.month - c["today"].month
    if shift(c["today"], elapsed) > day:
        elapsed -= 1
    goals = ZERO
    freed = ZERO
    for g in s["goals"]:
        amount = min(g["monthly"], max(ZERO, g["gap"] - elapsed * g["monthly"]))
        if g["id"] == p.goal:
            freed = amount
        else:
            goals += amount
    future = c["disposable"] + released(c, day)
    return future - quote["emi"], goals, freed


def sustainability(p, c, s, quote, result):
    day = p.planned
    surplus, goals, freed = recurring(p, c, s, quote, day)
    # Include each adjusted instalment and any remaining outlook after payoff.
    draw = ZERO
    committed_draw = ZERO
    count = 0
    last = None
    schedule = quote["schedule"]
    for i in range(max(p.horizon, len(schedule))):
        start = shift(day, i)
        if start >= result["end"]:
            break
        due = schedule[i]["amount"] if i < len(schedule) else ZERO
        deficit = due - c["disposable"] - released(c, start)
        committed_draw += max(ZERO, deficit + recurring(p, c, s, quote, start)[1])
        if deficit > 0:
            draw += deficit
            count += 1
            last = shift(day, i + 1)
    persistent = c["disposable"] + c["tracked"] < 0
    risk = (
        "Persistent deficit"
        if persistent
        else "Temporary deficit"
        if count
        else "Goal funding pressure"
        if surplus < goals
        else "Payments covered"
    )
    deficit = max(ZERO, -surplus)
    result.update(
        surplus=surplus,
        after_goals=surplus - goals,
        released_goal=freed,
        debt=c["values"]["debt"] - released(c, day),
        drawdown=draw,
        committed_draw=committed_draw,
        deficit=deficit,
        deficit_months=count,
        last_deficit=last,
        sustainability=risk,
        runway=int(max(ZERO, result["unprotected"]) // deficit) if deficit else None,
    )


def monthly(p, c, s, points):
    """Reconcile the no-purchase path at each savings anniversary."""
    v = c["values"]
    opening = v["liquid"] - s["cards"]
    previous = s["allocated"]
    start = opening - previous - c["floor"]
    rows = []
    n = 0
    for day, balance, reserved, linked in points:
        if day != shift(c["today"], n):
            continue
        income = v["income"] if n else ZERO
        expenses = v["essential"] + v["discretionary"] if n else ZERO
        loans = opening + income - expenses - balance
        saving = reserved + linked - previous
        protected = reserved + linked + protection(c, day)
        rows.append(
            {
                "date": day,
                "opening": start,
                "income": income,
                "expenses": expenses,
                "loans": loans,
                "allocations": saving,
                "net": income - expenses - loans - saving,
                "balance": balance,
                "protected": protected,
                "capacity": balance - protected + linked,
                "reserve": protection(c, day),
                "linked": linked,
            }
        )
        opening = balance
        previous = reserved + linked
        start = balance - protected
        n += 1
        if n > p.horizon:
            break
    return rows


def rank(options):
    for o in options:
        o["financing"] = o["fee"] + o["interest"]
        o["highlights"] = []
    if len(options) < 2:
        return
    for key, label in [
        ("cost", "Lowest total cost"),
        ("upfront", "Lowest upfront"),
        ("financing", "Lowest financing cost"),
        ("post", "Most liquidity"),
        ("emi", "Lowest monthly payment"),
    ]:
        best = (max if key == "post" else min)(o[key] for o in options)
        winners = [o for o in options if o[key] == best]
        for o in winners:
            o["highlights"].append(label + (" · tied" if len(winners) > 1 else ""))
