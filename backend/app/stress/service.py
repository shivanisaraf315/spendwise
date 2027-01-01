from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from functools import partial

from app.planning.service import ZERO, cash, shift
from app.purchases.service import coverage, prepare_plan

from .assessment import assess, recovery
from .events import InvalidShock, cycle, effects
from .schemas import Adjustment


@dataclass
class Funds:
    free: Decimal
    reserve: Decimal
    unpaid: Decimal = ZERO
    peak: Decimal = ZERO
    used: Decimal = ZERO
    runway: Decimal | None = None
    free_runway: Decimal | None = None
    gap_date: date | None = None
    depleted: date | None = None
    first_use: date | None = None
    month_used: Decimal = ZERO
    month_peak: Decimal = ZERO

    def transact(self, value, when, i, begin, last, markers, uniform=False):
        if value >= 0:
            paid = min(value, self.unpaid)
            self.unpaid -= paid
            self.free += value - paid
            return
        cost = -value
        funds = self.free + self.reserve

        def elapsed(balance):
            return Decimal(i) + (
                min(Decimal(1), balance / cost)
                if uniform
                else Decimal((when - begin).days)
                / (last - begin + timedelta(days=1)).days
            )

        if self.free_runway is None and cost > self.free:
            self.free_runway = elapsed(self.free)
        if cost > funds and self.runway is None:
            self.runway = elapsed(funds)
            self.gap_date = when
            markers.append("First unpaid obligation")
        taken = min(self.free, cost)
        self.free -= taken
        draw = min(self.reserve, cost - taken)
        if draw:
            if self.first_use is None:
                self.first_use = when
                markers.append("Reserve use begins")
            self.reserve -= draw
            self.used += draw
            self.month_used += draw
            if not self.reserve and self.depleted is None:
                self.depleted = when
                markers.append("Reserve depleted")
        self.unpaid += cost - taken - draw
        self.peak = max(self.peak, self.unpaid)
        self.month_peak = max(self.month_peak, self.unpaid)


def simulate(s, c, events, horizon, a, buffer):
    today = c["today"]
    v = c["values"]
    series, end = effects(events, c, horizon)
    start = min((cycle(today, e.start) for e in events), default=0)
    groups = sorted(
        s["goals"], key=lambda g: (g.get("deadline") or today, str(g["id"]))
    )
    held = {g["id"]: ZERO if g["id"] in a.release else g["allocated"] for g in groups}
    opening = v["liquid"]
    available = max(ZERO, opening - sum(held.values(), ZERO))
    reserve = min(c["designated"], available)
    initial_reserve = reserve
    free = available - reserve
    initial_free = free
    funds = Funds(free, reserve)
    debt_gap = essential_gap = breach = None
    affected = set()
    first_missed = {}
    completion = {
        g["id"]: today for g in groups if not g["gap"] and g["id"] not in a.release
    }
    rows = []
    dues = [ZERO] * horizon
    for due, value in s["dated"]:
        n = max(0, cycle(today, due))
        if n < horizon:
            dues[n] += value
    if a.saving > v["essential"]:
        raise InvalidShock("Recurring savings cannot exceed essential costs.")
    limit = a.months or max(1, end - start)
    for i, r in enumerate(series):
        begin = shift(today, i)
        date = shift(today, i + 1) - timedelta(days=1)
        markers = r["markers"]
        if i == start:
            pre = opening
            pre_reserve = funds.reserve
        active = start <= i < start + limit
        discretionary = (
            cash(v["discretionary"] * (100 - a.cut) / 100)
            if active
            else v["discretionary"]
        )
        essentials = v["essential"] + r["extra"] - (a.saving if active else ZERO)
        if essentials < 0:
            raise InvalidShock("Combined reductions exceed essential expenses.")
        income = r["income"] + (a.freelance if active else ZERO)
        bonus = r["bonus"] + (a.bonus if i == start else ZERO)
        debt = c["estimated"] + dues[i]
        additional = r["debt"]
        card = c["cards"] if i == 0 else ZERO
        mandatory = essentials + debt + additional
        expenses = mandatory + discretionary
        recurring = income - expenses
        net = recurring + bonus + r["refund"] - r["once"] - card
        opening_reserve = funds.reserve
        opening_free = funds.free
        funds.month_used = ZERO
        funds.month_peak = ZERO

        post = partial(funds.transact, i=i, begin=begin, last=date, markers=markers)
        post(bonus, begin)
        post(-card, begin)
        if card and funds.unpaid and not debt_gap:
            debt_gap = begin
        for when, value in sorted(r["lumps"], key=lambda item: (item[0], -item[1])):
            post(value, when)
            if value < 0 and funds.unpaid and not essential_gap:
                essential_gap = when
        # Spread the net recurring deficit across a cycle. Essentials and debt
        # are tested before discretionary spending against available cash.
        resources = funds.free + funds.reserve + income
        if resources < essentials and not essential_gap:
            essential_gap = date
        if resources < mandatory and debt + additional > 0 and not debt_gap:
            debt_gap = date
        post(recurring, date, uniform=True)
        refill = min(funds.free, max(ZERO, c["designated"] - funds.reserve))
        funds.reserve += refill
        funds.free -= refill
        contributed = ZERO
        behind = ZERO
        for g in groups:
            key = g["id"]
            target = g["allocated"] + g["gap"]
            due = min(target, g["allocated"] + (i + 1) * g["monthly"])
            if not (active and key in a.pause):
                add = min(funds.free, g["monthly"], target - held[key])
                held[key] += add
                funds.free -= add
                contributed += add
            if held[key] < due:
                affected.add(key)
                first_missed.setdefault(key, (begin, date))
                behind += due - held[key]
            if held[key] >= target and key not in completion:
                completion[key] = shift(today, i + 1)
        protected = sum(held.values(), ZERO)
        closing = funds.free + funds.reserve + protected
        required = mandatory * v["months"] if c["variable"] else c["target"]
        deficit = max(ZERO, required - funds.reserve)
        if deficit and breach is None:
            breach = date
        rows.append(
            {
                "date": date,
                "begin": begin,
                "opening": opening,
                "opening_free": opening_free,
                "normal": v["income"],
                "income": income,
                "bonus": bonus,
                "essential": essentials,
                "extra": r["extra"],
                "discretionary": discretionary,
                "existing": debt,
                "additional": additional,
                "interest": r["interest"],
                "cards": card,
                "once": r["once"],
                "refund": r["refund"],
                "contribution": contributed,
                "net": net,
                "recurring": recurring,
                "burn": max(ZERO, -net),
                "deficit": max(ZERO, -recurring),
                "obligations": expenses + card + r["once"],
                "reserve_used": funds.month_used,
                "refill": refill,
                "reserve": funds.reserve,
                "opening_reserve": opening_reserve,
                "protected": protected + funds.reserve,
                "behind": behind,
                "closing": closing,
                "free": funds.free,
                "unpaid": funds.unpaid,
                "peak": funds.month_peak,
                "breach": deficit,
                "coverage": coverage(funds.reserve, mandatory),
                "markers": markers,
            }
        )
        opening = closing
    no_recovery = not events and not any(
        row["net"] < 0
        or row["recurring"] < 0
        or row["peak"]
        or row["reserve_used"]
        or row["behind"]
        for row in rows
    )
    milestones = recovery(rows, end, pre, pre_reserve, no_recovery)

    goals = [
        {
            "name": g["name"],
            "deadline": g.get("deadline"),
            "first_missed": first_missed.get(g["id"]),
            "expected": g["eta"] if "eta" in g else today
            if not g["gap"]
            else next(
                (
                    shift(today, j)
                    for j in range(1, horizon + 1)
                    if j * g["monthly"] >= g["gap"]
                ),
                None,
            ),
            "projected": completion.get(g["id"]),
            "paused": g["id"] in a.pause,
            "released": g["id"] in a.release,
        }
        for g in groups
        if g["id"] in affected or g["id"] in a.release or g["id"] in a.pause
    ]
    return dict(
        first_pressure=next(
            (
                r["date"]
                for r in rows
                if r["net"] < 0
                or r["recurring"] < 0
                or r["breach"]
                or r["peak"]
                or r["reserve_used"]
                or r["behind"]
                or r["free"] + r["reserve"] <= buffer
            ),
            None,
        ),
        rows=rows,
        runway=cash(funds.runway if funds.runway is not None else Decimal(horizon)),
        free_runway=cash(
            funds.free_runway if funds.free_runway is not None else Decimal(horizon)
        ),
        accessible=available,
        unallocated=initial_free,
        initial_reserve=initial_reserve,
        used=funds.used,
        first_use=funds.first_use,
        depleted=funds.depleted,
        first_gap=funds.gap_date,
        peak=funds.peak,
        breach=breach,
        essential_gap=essential_gap,
        debt_gap=debt_gap,
        goals=goals,
        milestones=milestones,
        no_recovery=no_recovery,
        ongoing=end >= horizon,
        pre=pre,
        shock_cost=sum((r["once"] + r["extra"] - r["refund"] for r in rows), ZERO),
        worst=max(r["deficit"] for r in rows),
        **assess(rows, buffer, funds.used, funds.peak, affected),
    )


def evaluate(p, s):
    if (p.adjustment.pause | p.adjustment.release) - {g["id"] for g in s["goals"]}:
        raise LookupError
    designated = p.designated if p.designated is not None else s["designated"]
    c = prepare_plan(p.overrides, {**s, "designated": designated})
    if c["missing"]:
        return {"context": c, "status": "Insufficient information"}
    if c["values"]["liquid"] < c["allocated"]:
        raise InvalidShock(
            "Liquid funds cannot back existing goal allocations. Review your baseline."
        )
    normal = simulate(s, c, [], p.horizon, Adjustment(), p.buffer)
    stress = simulate(s, c, p.events, p.horizon, Adjustment(), p.buffer)
    protected = (
        simulate(
            s,
            c,
            p.alternative or p.events,
            p.horizon,
            p.adjustment.model_copy(update={"release": set()}),
            p.buffer,
        )
        if p.adjustment.release
        else None
    )
    adjusted = simulate(
        s, c, p.alternative or p.events, p.horizon, p.adjustment, p.buffer
    )
    adjusted["protected_runway"] = (
        protected["runway"] if protected else adjusted["runway"]
    )

    def difference(stress, adjusted):
        changes = {k: stress[k] - adjusted[k] for k in ("peak", "worst", "used")}
        changes["runway"] = adjusted["runway"] - stress["runway"]

        def full(plan):
            return next(
                (
                    i
                    for i, r in enumerate(plan["rows"])
                    if r["date"] == plan["milestones"]["full"]
                ),
                None,
            )

        x, y = full(stress), full(adjusted)
        changes["faster"] = x - y if x is not None and y is not None else None
        return changes

    # Sequential marginal effects account for interactions.
    impacts = []
    previous = stress
    current = Adjustment(months=p.adjustment.months)
    variants = p.alternative or p.events
    if p.alternative:
        previous = simulate(s, c, variants, p.horizon, current, p.buffer)
        impacts.append({"label": "Revised event terms", **difference(stress, previous)})
    for field, label in [
        ("cut", "Optional spending"),
        ("saving", "Living costs"),
        ("freelance", "Freelance income"),
        ("bonus", "One-off compensation"),
        ("pause", "Pause contributions"),
        ("release", "Release savings"),
    ]:
        if value := getattr(p.adjustment, field):
            current = current.model_copy(update={field: value})
            plan = (
                adjusted
                if current == p.adjustment
                else simulate(s, c, variants, p.horizon, current, p.buffer)
            )
            impacts.append({"label": label, **difference(previous, plan)})
            previous = plan
    return {
        "context": c,
        "normal": normal,
        "stress": stress,
        "adjusted": adjusted,
        "changes": difference(stress, adjusted),
        "impacts": impacts,
    }
