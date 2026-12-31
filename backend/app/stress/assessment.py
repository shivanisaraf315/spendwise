from app.planning.service import ZERO


def assess(rows, buffer, used, peak, affected):
    reasons = []
    actions = []
    if peak:
        status = "Critical funding shortfall"
        reasons.append("Permitted funds cannot pay every obligation on time.")
        actions.append(
            "Cover the peak unpaid amount with extra unrestricted savings or reduce optional spending before the first gap."
        )
    elif rows[-1]["recurring"] < 0 or any(
        r["free"] + r["reserve"] <= buffer for r in rows
    ):
        status = "High financial risk"
        reasons.append(
            "Recurring cash flow ends in deficit or available liquidity reaches the selected minimum."
        )
        actions.append(
            "Compare a lasting income change or lower recurring costs. Temporary receipts cannot sustain a recurring deficit."
        )
    elif used:
        status = "Emergency reserves required"
        reasons.append("Unallocated cash runs out during the projection.")
    elif affected or any(
        r["net"] < 0 or r["breach"] or r["recurring"] < 0 for r in rows
    ):
        status = "Manageable with adjustments"
        reasons.append(
            "Monthly pressure, an underfunded reserve or a goal delay needs attention."
        )
    else:
        status = "Financially stable under this scenario"
        reasons.append(
            "Payments and planned savings fit within the projection and the selected liquidity minimum."
        )
    if affected:
        actions.append(
            "Review delayed goal dates and resume contributions when unrestricted cash returns."
        )
    if used or any(r["breach"] for r in rows):
        actions.append(
            "Restore emergency protection before increasing optional spending."
        )
    if any(r["income"] < r["normal"] for r in rows):
        reasons.append("Recurring income falls below the baseline.")
    if any(r["once"] or r["extra"] > ZERO for r in rows):
        reasons.append("Unexpected costs raise the cash requirement.")
    if any(r["additional"] > 0 for r in rows):
        reasons.append("New debt payments compete with essential spending.")
    return {
        "status": status,
        "reasons": reasons,
        "actions": actions
        or [
            "Keep essential bills and debt payments funded. Review the assumptions if circumstances change."
        ],
    }


def recovery(rows, end, opening, reserve, no_recovery):
    checks = {
        "income": lambda r: r["income"] >= r["normal"],
        "positive": lambda r: r["recurring"] > 0,
        "paid": lambda r: not r["unpaid"],
        "emergency": lambda r: r["reserve"] >= reserve,
        "goals": lambda r: not r["behind"],
        "liquid": lambda r: r["closing"] >= opening,
    }

    def first(test):
        return next((r["date"] for r in rows[end:] if test(r)), None)

    if no_recovery:
        return dict.fromkeys([*checks, "full"])
    dates = {k: first(test) for k, test in checks.items()}
    dates["full"] = first(lambda r: all(test(r) for test in checks.values()))
    if not any(r["peak"] for r in rows):
        dates["paid"] = None
    if dates["full"]:
        next(r for r in rows if r["date"] == dates["full"])["markers"].append(
            "Full recovery"
        )
    return dates
