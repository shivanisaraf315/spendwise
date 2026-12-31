from app.planning.service import ZERO


def decide(result, inputs, context):
    risks = list(context["warnings"])
    reasons = []
    actions = []
    if result["shortfall"]:
        risks.append(
            "Accessible funds would fall below the required emergency reserve."
        )
    if result["deficit_months"]:
        risks.append(
            "Payments exceed recurring income after living costs. The projection depends on accumulated savings."
        )
        actions.append(
            "Reduce the financed principal or recurring expenses by enough to cover the monthly deficit. Recheck reserves after any larger down payment."
        )
    if result["after_goals"] < 0:
        risks.append(
            "Recurring income cannot cover all planned contributions alongside this purchase."
        )
    if result["gap"]:
        reasons.append(
            "The plan falls below protected funds or exceeds the selected account."
        )
        if result["account_gap"]:
            risks.append(
                "The payment account has insufficient funds. Future income is not assigned to a specific account."
            )
        if result["goal_risk"]:
            risks.append("The purchase would put unrelated goal funding at risk.")
        if result["wait"] is not None:
            verdict = "Better to wait"
            actions.append(
                "Move the purchase to a feasible date shown below, then recheck current balances."
            )
        else:
            verdict = "Currently unaffordable"
            actions.append(
                "Reduce the price or add unrestricted savings equal to the funding gap."
            )
            reasons.append(
                "No later date meets the account and protection checks within the search window."
            )
    else:
        reasons.append(
            "The selected account and protected balances pass every check from purchase through the projection end."
        )
        if result["minimum"] <= inputs.buffer:
            risks.append(
                "The smallest projected cushion reaches your caution threshold."
            )
        if result["surplus"] == ZERO:
            risks.append(
                "Monthly cash flow after commitments is not positive. Existing savings may be needed."
            )
        if result["dti"] is None:
            risks.append("Debt to income is unavailable without positive income.")
        elif inputs.dti_limit is not None and result["dti"] >= inputs.dti_limit:
            risks.append("Debt payments reach your selected share of income.")
        if result["delays"]:
            risks.append(
                "Some goals already need a higher contribution or have a possible funding delay."
            )
        verdict = "Affordable with caution" if risks else "Affordable"
        actions.append(
            "Keep a larger cushion above the protected minimum or lower the purchase price."
        )
    if result["interest"] or result["fee"]:
        actions.append(
            "Compare a larger down payment or fewer instalments against the upfront cash requirement."
        )
    if inputs.priority == "optional":
        actions.append(
            "For an optional purchase, compare waiting against financing costs."
        )
    if not risks:
        risks.append(
            "Changes to income, costs or payment dates could reduce the projected cushion."
        )
    return {"verdict": verdict, "reasons": reasons, "risks": risks, "actions": actions}
