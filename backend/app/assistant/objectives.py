"""Resolve objectives independently of topic words and bind scenario slots."""

import re
from decimal import Decimal

from .language import AMOUNT, PERIOD, amount, clarify
from .schemas import Call, Disruption

SIGNALS = {
    "job": r"job loss|lose (?:my |our |a )?job|lost my job|laid off|layoff|unemploy\w*|out of work|without (?:a job|income)|fired|income stops",
    "salary": r"(?:salary|income|pay|earnings) (?:is |gets? |was )?(?:fall\w*|drop\w*|cut|reduc\w*|decreas\w*|shrinks?)|(?:cut|drop|reduction) in (?:my )?(?:salary|income|pay)",
    "medical": r"medical (?:bill|cost|emergency|expense)s?|hospital (?:bill|cost)s?|hospitali[sz]ation",
    "expense": r"(?:unexpected|emergency|unplanned|sudden|surprise|one.off) (?:expense|cost|bill)s?",
    "installment": r"(?:new|extra|additional|another) (?:monthly )?emi",
    "saving": r"savings?|save|put aside|set aside",
    "spending": r"spen\w*|expenses?|outgoings?|costs?",
    "improve": r"improve|boost|grow|raise|increase|more|maximi[sz]e|opportunities|tips",
    "cut": r"cut|reduce|trim|lower|curb|scale back|spend less|economi[sz]e",
    "top": r"most|largest|biggest|top|highest|maximum",
    "choice": r"better|cheaper|best|cheapest|preferable|less expensive|lowest cost|costs less|which option",
    "purchase": r"purchase|buy|afford|cash (?:vs|versus|or)",
}


def resolve(q, previous):
    def has(expr):
        return re.search(r"\b(?:" + expr + r")\b", q)

    q = re.sub(r"\b(?:a|one) year\b", "1 year", q)
    tags = {key for key, pattern in SIGNALS.items() if has(pattern)}
    last = previous.tool if previous else None
    percent = re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|per cent|percent)", q)
    pct = Decimal(percent[0]) if len(percent) == 1 else None
    events = tags & {"job", "salary", "medical", "expense", "installment"}
    follow = (
        last == "stress"
        and not events
        and (
            has(
                "protect|allocated|contributions?|recovery|discretionary|keep funding|pause|continue|tomorrow"
            )
            or re.fullmatch(
                r"(?:for |by )?\d+(?:\.\d+)?\s*(?:months?|years?|%|percent)?", q
            )
            or re.fullmatch(AMOUNT, q)
        )
    )
    if (events or follow) and "purchase" not in tags:
        if (
            len(percent) > 1
            or has("job loss")
            and "salary" in events
            or {"job", "salary"} <= events
        ):
            return clarify("Use one income disruption and one percentage per step.")
        previous_call = previous if follow else None
        data = (
            previous_call.disruption.model_dump()
            if previous_call and previous_call.disruption
            else {}
        )
        for key in events - {"job", "salary"}:
            data[key] = True
        shock = (
            previous_call.shock
            if follow
            else "job"
            if "job" in events
            else "salary"
            if "salary" in events
            else "other"
        )
        dates = re.findall(
            r"\b(?:tomorrow|next month|today|\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})\b", q
        )
        durations = re.findall(r"\b(\d+)\s*(months?|years?)\b", q)
        if (
            len(dates) > 1
            or len(durations) > 1
            or re.search(r"(?<!\d)-\s*₹?\d|\d\.\d+\s*(months?|years?)", q)
            or has("next week|next year|yesterday")
        ):
            return clarify(
                "Use one start date (DD/MM/YYYY), a shared duration in whole months and positive amounts."
            )
        if not dates and re.search(
            r"\b(?:on|from|starting|in)\s+(?:\d{1,2}/|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)",
            q,
        ):
            return clarify(
                "Please give the start date in DD/MM/YYYY format.",
                "/decision-lab/stress",
            )
        if dates:
            data["start"] = dates[0]
        term = previous_call.term if follow else None
        if durations:
            n, unit = durations[0]
            term = int(n) * (12 if unit.startswith("year") else 1)
        if has("how long|runway|survive|last me|until|depletion"):
            data["open_ended"] = True
        if has(
            "without affecting|protect|preserve|untouched|intact|shield|without touching|keep funding|contributions?|pause|continue"
        ):
            data["protect"] = (
                "held"
                if has("allocated|pause|held|existing allocations")
                else "continue"
                if has("contributions?|continue|keep funding")
                else "ask"
            )
            m = re.search(r"(?:my|the|our) ([\w -]{1,60}?) (?:savings? )?goals?\b", q)
            if m and m[1] not in (
                "savings",
                "existing",
                "other",
                "current",
                "financial",
            ):
                data["goal"] = re.split(r"\b(?:my|the|our) ", m[1])[-1]
        rate = previous_call.rate if follow else None
        if has("discretionary") or data.get("cutting"):
            data["cutting"] = pct is None
            data["cut"] = pct
        elif pct is not None:
            rate = pct
        cleaned = re.sub(
            r"\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2}|\d+(?:\.\d+)?\s*(?:months?|years?|%|per cent|percent)",
            " ",
            q,
        )
        values = [amount(m[0].rstrip(", ")) for m in re.finditer(AMOUNT, cleaned)]
        fields = []
        if data.get("medical") or data.get("expense"):
            fields.append("cost")
        if data.get("installment"):
            fields.append("extra_emi")
        if len(fields) == 2 and len(values) == 2:
            # Bind each amount only when its clause describes one type of expense.
            assigned = {}
            for clause in re.split(r"\b(?:and|plus|along with)\b", cleaned):
                amounts = [
                    amount(m[0].rstrip(", ")) for m in re.finditer(AMOUNT, clause)
                ]
                is_emi = bool(re.search(SIGNALS["installment"], clause))
                is_cost = bool(
                    re.search(SIGNALS["medical"], clause)
                    or re.search(SIGNALS["expense"], clause)
                )
                if len(amounts) == 1 and is_emi != is_cost:
                    assigned["extra_emi" if is_emi else "cost"] = amounts[0]
            if len(assigned) == 2:
                data.update(assigned)
                values = []
        if follow:
            fields = [k for k in fields if not data.get(k)]
        if (
            len(values) > len(fields)
            or len(fields) > 1
            and values
            or data.get("medical")
            and data.get("expense")
        ):
            return clarify(
                "Please separate expenses and EMI amounts. For an income cut give a percentage.",
                "/decision-lab/stress",
            )
        if values:
            data[fields[0]] = values[0]
        return Call(
            tool="stress",
            shock=shock,
            term=term,
            rate=rate,
            disruption=Disruption(**data),
        )
    if (
        last in ("purchase", "finance")
        and has("change down payment|change my down payment")
        and not re.search(r"\d", q)
    ):
        return clarify(
            "How much would you pay upfront? Include the word upfront.", "/decision-lab"
        )
    if (
        last in ("purchase", "finance")
        and has("compare with emi")
        and re.search(r"\d", q)
    ):
        return None
    if "purchase" in tags:
        return None
    if (
        "choice" in tags
        or last in ("purchase", "finance")
        and has("reserve|emergency fund impact|compare with emi")
    ):
        if last not in ("purchase", "finance"):
            return clarify(
                "Which purchase should I compare? Give its price, annual rate and term.",
                "/decision-lab",
            )
        focus = (
            "reserve"
            if has("reserve|emergency fund")
            else "cost"
            if has("cheaper|cheapest|costs less|lowest cost")
            else "better"
        )
        return previous.model_copy(
            update={
                "tool": previous.tool if focus == "reserve" else "finance",
                "focus": focus,
            }
        )
    if has("savings? rate") and has(r"why|lower|declin\w*|drop\w*|decreas\w*"):
        return Call(tool="rate", query="why")
    focus = None
    if "top" in tags and ("spending" in tags or has(r"categor\w*")):
        focus = "top"
    elif (
        "spending" in tags
        and has(r"why|driv\w*|explain|reason")
        and has(r"more|higher|increase\w*|ris\w*|jump\w*|up|grew")
    ):
        focus = "drivers"
    elif "cut" in tags and pct is not None:
        focus = "cut"
    elif (
        {"saving", "improve"} <= tags
        or {"spending", "cut"} <= tags
        or has("find savings opportunities|where can i save")
    ):
        focus = "improve"
    if focus:
        periods = re.findall(PERIOD, q)
        if len(periods) > 1:
            return clarify("Choose one spending period.")
        return Call(
            tool="category",
            focus=focus,
            reduction=pct if focus == "cut" else None,
            query=q,
            period=periods[0] if periods else "",
        )
    return None
