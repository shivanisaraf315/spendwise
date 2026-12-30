from calendar import monthrange
from datetime import date
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, localcontext

from app.analytics.service import ratio

ZERO = Decimal("0.00")


def cash(x):
    return x.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)


def shift(day, n):
    year, m = divmod(day.year * 12 + day.month - 1 + n, 12)
    return date(year, m + 1, min(day.day, monthrange(year, m + 1)[1]))


def duration(gap, rate):
    if gap <= 0:
        return 0
    if rate > 0:
        return int((gap / rate).to_integral_value(rounding=ROUND_CEILING))
    return None


def goal_summary(goal, allocated, today):
    gap = goal.target - allocated
    months = (goal.deadline.year - today.year) * 12 + goal.deadline.month - today.month
    if months > 0 and shift(today, months) > goal.deadline:
        months -= 1
    months = max(0, months)
    need = (gap / max(months, 1)).quantize(Decimal(".01"), rounding=ROUND_CEILING)
    count = duration(gap, goal.monthly)
    eta = (
        shift(today, count)
        if count and count < (10000 - today.year) * 12 - today.month + 1
        else None
    )
    status = (
        "Completed"
        if not gap
        else "On track"
        if eta and eta <= goal.deadline
        else "Behind schedule"
    )
    return {
        "allocated": allocated,
        "gap": gap,
        "progress": ratio(allocated, goal.target),
        "required": need,
        "eta": eta,
        "status": status,
    }


def emi(balance, rate, n):
    if n <= 0 or balance < 0 or rate < 0:
        raise ValueError
    with localcontext() as ctx:
        ctx.prec = 50
        r = rate / Decimal(1200)
        return cash(balance * r / (1 - (1 + r) ** (-n)) if r else balance / n)


def loan_summary(loan, history):
    # Replay paid splits in submission order. A partly paid instalment stays open.
    balance = loan.opening
    index = loan.tenure - loan.remaining
    known = loan.rate is not None
    fixed = emi(balance, loan.rate, loan.remaining) if known else loan.payment
    if known and balance:
        fixed = max(fixed, cash(balance * loan.rate / 1200) + Decimal(".01"))
    part = None

    def due():
        interest = cash(balance * loan.rate / 1200) if known else ZERO
        amount = (
            balance + interest
            if known and index == loan.tenure - 1
            else min(fixed, balance + interest)
            if known
            else fixed
        )
        return amount, interest

    for p in history:
        if not p.prepay:
            amount, interest = part or due()
            left = amount - p.interest - p.principal
            part = (left, interest - p.interest) if left else None
            if not part:
                index += 1
        balance -= p.principal
    current = balance
    next_due = shift(loan.start, index) if balance else None
    amount, interest = part or due()
    partial = part is not None
    schedule = []
    paid_interest = sum((p.interest for p in history), ZERO)
    if known:
        while balance > 0 and index < loan.tenure:
            payment, charge = part or due()
            principal = payment - charge
            balance -= principal
            schedule.append(
                {
                    "date": shift(loan.start, index),
                    "amount": payment,
                    "principal": principal,
                    "interest": charge,
                    "balance": balance,
                }
            )
            index += 1
            part = None
    total = (
        paid_interest + sum((r["interest"] for r in schedule), ZERO) if known else None
    )
    return {
        "outstanding": current,
        "emi": fixed,
        "due": next_due,
        "due_amount": amount if current else ZERO,
        "due_interest": interest if known and current else None,
        "partial": partial,
        "count": len(schedule)
        if known
        else max(loan.tenure - index, 0)
        if current
        else 0,
        "progress": ratio(loan.principal - current, loan.principal),
        "schedule": schedule,
        "interest": total,
        "total": loan.opening + total if known else None,
        "paid_interest": paid_interest,
    }


def reserve_summary(settings, free, essential, debt):
    cost = essential + debt if essential is not None and debt is not None else None
    target = settings.target or (cost * settings.months if cost else None)
    funded = min(settings.designated, max(free, ZERO))
    gap = max(ZERO, target - funded) if target else None
    return {
        "funded": funded,
        "outflows": cost,
        "required": target,
        "coverage": cash(funded / cost) if cost else None,
        "gap": gap,
        "progress": min(Decimal(100), ratio(funded, target)) if target else None,
        "eta": duration(gap, settings.monthly) if gap is not None else None,
    }
