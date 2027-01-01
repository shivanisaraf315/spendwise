"""Bounded plans over deterministic services inside one read-only snapshot."""

from datetime import date, datetime, timedelta

from app.analytics.service import month
from app.budgets.repository import workspace
from app.budgets.service import inr
from app.forecast.repository import snapshot
from app.forecast.service import forecast
from app.planning.service import ZERO, cash
from app.purchases.service import terms
from app.stress.events import InvalidShock, cycle
from app.stress.schemas import Scenario
from app.stress.service import evaluate

from .language import clarify
from .schemas import Answer, Item, stamp


def money(value):
    return ("−" if value < 0 else "") + "₹" + inr(abs(value))


def row(label, value, detail="", unit="INR"):
    return Item(label=label, value=value, detail=detail, unit=unit)


def change_text(delta):
    if not delta:
        return "Net spending was unchanged"
    direction = "rose" if delta > 0 else "fell"
    return f"Net spending {direction} by {money(abs(delta))}"


def spending(repo, c, current, prior, cats):
    s = current["summary"]
    period = stamp(current["start"]) + " – " + stamp(current["end"])
    rows = current["spending"]
    positive = [x for x in rows if x["amount"] > 0]
    if not current["count"] or not positive:
        return clarify(
            "There is no positive net expense to analyse for " + period + ".",
            "/transactions",
        )

    def classification(x):
        return (cats[x["id"]].classification if x["id"] else None) or "unclassified"

    items = [row(x["name"], x["amount"], classification(x)) for x in rows]
    kind = "Calculated"
    source = "Category spending"
    if c.focus == "top":
        high = positive[0]["amount"]
        names = [x["name"] for x in positive if x["amount"] == high]
        text = (
            ", ".join(names[:4])
            + (" and others" if len(names) > 4 else "")
            + (" tied for first at " if len(names) > 1 else " led spending at ")
            + money(high)
            + "."
        )
    elif c.focus == "cut":
        if len(rows) != 1 or not c.query:
            return clarify(
                "Which single expense category should I model?", "/transactions"
            )
        x = positive[0]
        if classification(x) != "discretionary":
            return clarify(
                "I won’t assume this expense is optional. Choose a category classified as discretionary.",
                "/transactions",
            )
        saving = cash(x["amount"] * c.reduction / 100)
        text = f"Cutting {x['name']} by {c.reduction}% would free {money(saving)} over this period if other costs stayed unchanged."
        items = [
            row("Potential saving", saving),
            *items,
            row("After reduction", x["amount"] - saving),
        ]
        kind = "Simulation"
    elif c.focus == "drivers":
        if not prior or not prior["count"]:
            return clarify(
                "I need recorded activity in the preceding period to explain a change.",
                "/analytics",
            )
        change = s["expenses"] - prior["summary"]["expenses"]
        previous = {x["id"]: x["amount"] for x in prior["spending"]}
        increases = sorted(
            ((x["amount"] - previous.get(x["id"], ZERO), x["name"]) for x in rows),
            reverse=True,
        )
        text = change_text(change) + "."
        if change > 0 and increases and increases[0][0] > 0:
            text += f" The largest category increase was {increases[0][1]} (+{money(increases[0][0])})."
        items = [
            row("Net change", change),
            row(
                "Previous net spending",
                prior["summary"]["expenses"],
                stamp(prior["start"]) + " – " + stamp(prior["end"]),
            ),
            *items,
        ]
    else:
        plans = snapshot(repo)
        capacity = forecast(plans, 1)["months"][0]["capacity"]
        budget = workspace(repo, month(current["start"]), compact=True, read_only=True)[
            "report"
        ]
        source = "Analytics · planning · budgets"
        optional = [x for x in positive if classification(x) == "discretionary"]
        text = "No positive spending is marked discretionary. Review unclassified entries before planning cuts."
        if optional:
            x = optional[0]
            text = f"Start with {x['name']}, your largest discretionary category at {money(x['amount'])}. A hypothetical 10% cut would free {money(cash(x['amount'] / 10))} this period."
        if prior and prior["count"]:
            delta = s["expenses"] - prior["summary"]["expenses"]
            text += f" {change_text(delta)} compared with {stamp(prior['start'])} – {stamp(prior['end'])}."
        items = [
            row(
                "Economic surplus",
                s["surplus"],
                "Income less net expenses, before goal allocations",
            ),
            row("Income", s["income"]),
            row("Net expenses", s["expenses"]),
            row(
                "Next month savings capacity",
                capacity,
                "Forecast after projected outflows. Missing history can prevent an estimate.",
            ),
        ]
        items.extend(row(k.title(), v) for k, v in current["classified"].items())
        if budget["amount"]:
            items.append(
                row("Monthly budget used", budget["percent"], budget["status"], "%")
            )
            if budget["over"]:
                text += " Over budget by " + money(budget["over"]) + "."
        if plans["reserve"]:
            gap = plans["reserve"]["gap"]
            items.append(row("Emergency reserve gap", gap))
            if gap and gap > 0:
                text += " Your emergency reserve is below target."
        items.append(row("Outstanding loan principal", plans["outstanding"]))
        items.extend(
            row("Next payment · " + l["name"], l["due_amount"], stamp(l["due"]))
            for l in plans["loans"]
            if not l["archived"] and l["outstanding"]
        )
        items.extend(
            row(
                "Planned monthly · " + g["name"],
                g["monthly"],
                "Remaining " + money(g["gap"]),
            )
            for g in plans["goals"]
            if not g["archived"] and g["gap"]
        )

    return Answer(
        text=text,
        assumptions=["Recorded period " + period + "."]
        + (
            [
                "Economic surplus is recorded income less net expenses after refunds. Loan principal and transfers are excluded.",
                "Forecast savings capacity is next month's projected income less spending, scheduled bills and full instalments, floored at zero. Goal contributions come afterwards.",
                "Historical essentials use recorded category classifications. Stress testing uses reserve settings, a three-month ledger median or profile estimates. Only identified discretionary spending is considered for cuts.",
            ]
            if c.focus == "improve"
            else []
        ),
        kind=kind,
        source=source,
        path="/analytics",
        items=items[:36],
    )


def comparison(c, p, result):
    names = {"cash": "Full cash", "emi": "Full EMI", "split": "Down payment + EMI"}
    options = result["options"]
    missing = result["context"]["missing"]
    if missing:
        # Contract totals are computable even when personal affordability is unknown.
        methods = ["cash", "emi"] + (["split"] if p.down else [])
        options = [terms(p, method, p.price) for method in methods]

    def leaders(metric):
        if missing:
            field = {
                "Lowest total cost": "cost",
                "Lowest upfront": "upfront",
                "Lowest monthly payment": "emi",
            }[metric]
            best = min(o[field] for o in options)
            return " and ".join(names[o["method"]] for o in options if o[field] == best)
        return " and ".join(
            names[o["method"]]
            for o in options
            if any(h.startswith(metric) for h in o["highlights"])
        )

    if len(options) > 1:
        text = f"Lowest total cost: {leaders('Lowest total cost')} at {money(min(o['cost'] for o in options))}. Least upfront: {leaders('Lowest upfront')}. Lowest monthly payment: {leaders('Lowest monthly payment')}."
        viable = [
            o
            for o in options
            if not missing
            and not o["gap"]
            and not o["shortfall"]
            and not o["delays"]
            and o["after_goals"] >= 0
            and not o["deficit"]
        ]
        if missing:
            text += (
                " Affordability, reserve and goal impact are unknown. Missing inputs: "
                + ", ".join(missing)
                + "."
            )
        elif viable:
            best = min(viable, key=lambda o: o["cost"])
            text += f" For low cost while covering planned commitments, {names[best['method']]} passes these checks. Simulator verdict: {best['verdict']}."
        else:
            text += " Every option shows a funding, repayment or goal risk. Review the gaps before deciding."
    else:
        text = "Full cash: " + options[0]["verdict"] + "."
    if not missing and (c.focus == "reserve" or len(options) == 1):
        text += (
            " Cash leaves a reserve shortfall of "
            + money(options[0]["shortfall"])
            + "."
            if options[0]["shortfall"]
            else " Cash meets the immediate reserve target."
        )
    assumptions = []
    if not missing:
        assumptions.append(
            f"Purchase today from pooled funds, including existing debt over the {p.horizon}-month projection."
        )
    if c.term:
        assumptions.append(
            f"{c.rate}% annual interest over {c.term} months."
            + (" No processing fee included." if not c.fee else "")
        )
    items = []
    for o in options:
        for field, label in [
            ("cost", "Total cost"),
            ("interest", "Interest"),
            ("fee", "Processing fee"),
            ("upfront", "Upfront"),
            ("emi", "Monthly EMI"),
            ("after_goals", "Monthly surplus after goals"),
            ("shortfall", "Reserve shortfall"),
            ("gap", "Funding gap"),
        ]:
            if field not in o:
                continue
            detail = ""
            if field == "cost" and not missing:
                detail = o["verdict"]
            if field == "gap":
                detail = (
                    "Goals at risk: " + ", ".join(o["delays"])
                    if o["delays"]
                    else "No flagged goal delays"
                ) + (" · " + o["risks"][0] if o["risks"] else "")
            items.append(
                row(names[o["method"]] + " · " + label, o[field], detail[:340])
            )
    return Answer(
        kind="Simulation",
        text=text,
        source="Purchase simulator",
        assumptions=assumptions,
        path="/decision-lab",
        items=items,
    )


def disruption(c, day, plan):
    from .schemas import Disruption

    d = c.disruption or Disruption()
    path = "/decision-lab/stress"

    def ask(text):
        return clarify(text, path)

    try:
        start = {
            "today": day,
            "tomorrow": day + timedelta(days=1),
            "next month": month(day, 1),
        }.get(d.start)
        if not start:
            start = (
                datetime.strptime(d.start, "%d/%m/%Y").date()
                if "/" in d.start
                else date.fromisoformat(d.start)
            )
    except ValueError:
        return ask("Give a valid date in DD/MM/YYYY format.")
    index = cycle(day, start)
    if not 0 <= index < 120:
        return ask("Choose a start within the next 120 monthly cycles.")
    selected = plan["goals"]
    if d.goal:
        selected = [g for g in selected if d.goal in g["name"].casefold()]
        if len(selected) != 1:
            return ask(
                "Which active goal should I protect? Please include its full name in the question."
            )
    if d.cutting:
        return ask("What percentage of discretionary spending should I cut?")
    if c.shock == "salary" and not c.rate:
        return ask("By what percentage would your salary fall?")
    if c.rate is not None and not 0 < c.rate <= 100:
        return ask("Choose an income loss above zero and at most 100%.")
    if (d.medical or d.expense) and not d.cost:
        return ask("What is the one-time expense in INR?")
    if d.installment and not d.extra_emi:
        return ask("What is the additional monthly EMI in INR?")
    recurring = c.shock != "other" or d.installment
    duration = c.term or (120 - index if d.open_ended and not d.installment else None)
    if recurring and not duration:
        return ask("For how many months would this disruption last?")
    if duration and duration + index > 120:
        return ask("The event must fit within 120 monthly cycles from today.")
    horizon = 120 if d.open_ended else min(120, max(12, index + (duration or 1) + 6))
    events = []

    def add(kind, n, **kwargs):
        events.append(
            {
                "name": kind,
                "kind": kind,
                "months": n,
                "start": start.isoformat(),
                **kwargs,
            }
        )

    if c.shock != "other":
        add(c.shock, duration, percent=c.rate or 100)
    if d.cost:
        add("medical" if d.medical else "custom", 1, once=str(d.cost))
    if d.extra_emi:
        add("emi", duration, debt=str(d.extra_emi))
    scenario = Scenario(
        name="Stress projection",
        events=events,
        horizon=horizon,
        adjustment={"cut": d.cut or 0},
    )
    try:
        result = evaluate(scenario, plan)
    except InvalidShock as exc:
        return ask(str(exc))
    context = result["context"]
    if context["missing"]:
        return ask(
            "Missing baseline inputs: "
            + ", ".join(context["missing"])
            + ". Complete your profile or stress estimates first."
        )
    s = result["adjusted"]
    first = s["rows"][index]
    gap = s["first_gap"]
    text = (
        f"At current spending, your funds cover {s['runway']} monthly cycles from today. The first projected shortfall is on {stamp(gap)}."
        if gap
        else f"Your commitments are funded throughout the {horizon}-month projection."
    )
    essential = s["essential_gap"]
    text += (
        f" Essentials are covered for {cycle(day, essential)} full cycles, with a gap by {stamp(essential)}."
        if essential
        else f" Essentials stay covered for all {horizon} months."
    )
    assumptions = [
        f"Start {stamp(start)} falls in the cycle beginning {stamp(first['begin'])}. Recurring changes apply to that whole cycle. One-time costs use their actual dates.",
        f"Projection limit: {horizon} months. Runway includes emergency funds and current discretionary spending. Essentials are tested before debt and discretionary spending.",
        "Unrestricted funds exclude goal allocations and designated emergency savings. Reserve draws are cumulative and can include funds replenished during the projection.",
        "Historical essentials reflect classified spending. The monthly stress baseline uses "
        + plan["sources"].get("essential", "the supplied scenario estimate")
        + ".",
        "Tracked EMI is the recurring loan amount. Actual cycle debt uses dated instalments plus only the excess mandatory debt estimate. Card balances and new EMIs are separate.",
    ]
    if c.shock != "other":
        assumptions.append(
            f"Income loss of {c.rate or 100}% for {duration} months, no replacement."
        )
    if d.cut:
        assumptions.append(f"Discretionary cut of {d.cut}% during the disruption.")
    items = [
        row("Unrestricted funds", s["unallocated"]),
        row("Protected goal allocations", plan["allocated"]),
        row("Monthly essentials", first["essential"]),
        row("Debt due in start cycle", first["existing"]),
        row("Extra EMI", first["additional"]),
        row("One-time expense", first["once"]),
        row("Reserve drawn", s["used"]),
        row("Peak arrears", s["peak"]),
        row("Funded runway", s["runway"], unit="months"),
    ]
    items.extend(
        [
            row("Starting emergency reserve", s["initial_reserve"]),
            row("Recorded recurring EMI", plan["tracked"]),
            row("Additional mandatory debt estimate", context["estimated"]),
            row("Card amount due", first["cards"]),
        ]
    )
    if s["debt_gap"]:
        text += " Debt payments first fall short by " + stamp(s["debt_gap"]) + "."
    if plan["goals"]:
        text += " Existing goal allocations stay protected."
    affected = [g for g in s["goals"] if any(x["name"] == g["name"] for x in selected)]
    missed = [g["first_missed"] for g in affected if g["first_missed"]]
    if missed:
        begin, end = min(missed)
        cycles = cycle(day, begin)
        text += (
            f" Contributions fall behind in the cycle ending {stamp(end)}, after {cycles} complete cycles."
            if cycles
            else f" Contributions fall behind in the first cycle, ending {stamp(end)}."
        )
    elif selected:
        text += (
            " Some unfinished goals have no contribution set."
            if any(g["gap"] and not g["monthly"] for g in selected)
            else " Planned contributions stay on track."
        )
    for g in selected[:10]:
        delay = next((x for x in affected if x["name"] == g["name"]), None)
        detail = (
            "Target "
            + stamp(g.get("deadline"))
            + " / At planned rate "
            + stamp(g.get("eta") or (delay and delay["expected"]))
        )
        if delay:
            detail += " / Under stress " + (
                stamp(delay["projected"])
                if delay["projected"]
                else "not reached within projection"
            )
        items.append(row(g["name"] + " allocated", g["allocated"], detail))
    if selected:
        assumptions.append(
            "Target is the saved deadline. At planned rate counts monthly contributions from today. A projected completion can fall after the target."
        )
    full = s["milestones"]["full"]
    assumptions.append(
        "Full recovery by " + stamp(full) + "."
        if full
        else "Full recovery is not established within the projection."
    )
    return Answer(
        kind="Simulation",
        source="Financial Stress Test",
        path=path,
        text=text,
        items=items,
        assumptions=assumptions,
    )
