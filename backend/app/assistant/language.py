"""Local, bounded rules. Only the current question and typed slots enter routing."""

import calendar
import re
from datetime import date, timedelta
from decimal import Decimal

from app.analytics.service import month

from .schemas import Answer, Call

WORDS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
]
MONTHS = {
    name.lower(): i
    for names in (calendar.month_name, calendar.month_abbr)
    for i, name in enumerate(names)
    if i
}
MONTH_PATTERN = r"\b(?:" + "|".join(MONTHS) + r")(?:\s+20\d\d)?\b"
PERIOD = rf"\b(?:yesterday|today|this week|this month|current month|last month|previous month|(?:last|previous) (?:3|6) months|this year|last year|next month|next financial year|next year|20\d\d)\b|{MONTH_PATTERN}"
AMOUNT = r"(?<![\w.,-])(?:₹\s*|rs\.?\s*)?(\d[\d,]*(?:\.\d{1,2})?)\s*(lakhs?|lacs?|crores?|k|thousand)?(?![\w.,]\d|\w)"


def amount(text):
    match = re.fullmatch(AMOUNT, text.strip().lower())
    if not match:
        raise ValueError
    number, unit = match.groups()
    if "," in number and not re.fullmatch(
        r"\d{1,2}(?:,\d{2})*,\d{3}(?:\.\d{1,2})?|\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?",
        number,
    ):
        raise ValueError
    factor = (
        1
        if not unit
        else 1000
        if unit in ("k", "thousand")
        else 10000000
        if unit.startswith("crore")
        else 100000
    )
    return Decimal(number.replace(",", "")) * factor


def bounds(period, today):
    first = month(today)
    if period == "today":
        return today, today
    if period == "yesterday":
        return (today - timedelta(days=1),) * 2
    if period == "this week":
        return today - timedelta(days=today.weekday()), today
    if period in ("this year", "last year", "next year") or period.isdigit():
        year = (
            int(period)
            if period.isdigit()
            else today.year + int(period == "next year") - int(period == "last year")
        )
        return date(year, 1, 1), today if year == today.year else date(year, 12, 31)
    if period == "next financial year":
        year = today.year + int(today.month >= 4)
        return date(year, 4, 1), date(year + 1, 3, 31)
    if period == "next month":
        return month(first, 1), month(first, 2) - timedelta(days=1)
    if period.startswith(("last ", "previous ")):
        return month(
            first, -(int(period.split()[1]) if period.endswith("months") else 1)
        ), first - timedelta(days=1)
    parts = period.split()
    if parts and parts[0] in MONTHS:
        m = MONTHS[parts[0]]
        start = date(
            int(parts[1]) if len(parts) > 1 else today.year - int(m > today.month), m, 1
        )
        return start, today if start == first else month(start, 1) - timedelta(days=1)
    return first, today


def periods(call, day):
    parts = call.period.split("|")
    if (
        call.tool == "compare"
        and len(parts) == 1
        and parts[0]
        in (
            "today",
            "yesterday",
            "this week",
            "last 3 months",
            "last 6 months",
            "previous 3 months",
            "previous 6 months",
        )
    ):
        start, end = bounds(parts[0], day)
        return [
            (start - (end - start) - timedelta(days=1), start - timedelta(days=1)),
            (start, end),
        ]
    if call.tool == "compare" and len(parts) == 1 and parts[0]:
        start, end = bounds(parts[0], day)
        return [
            (
                month(start, -12 if "year" in parts[0] or parts[0].isdigit() else -1),
                start - timedelta(days=1),
            ),
            (start, end),
        ]
    if call.tool == "compare" and len(parts) == 1:
        parts = (
            ["last year", "this year"]
            if "year" in call.query
            else ["last month", parts[0] or "this month"]
        )
    return [bounds(p, day) for p in parts]


def clarify(text, path="/dashboard"):
    return Answer(kind="Clarification", text=text, path=path)


def recognize(raw, previous=None):
    q = " ".join(raw.casefold().replace("’", "'").split()).strip(" ?.!")
    q = re.sub(
        r"\b("
        + "|".join(WORDS)
        + r")(?=\s+(?:months?|years?|lakhs?|crores?|percent)\b)",
        lambda m: str(WORDS.index(m[0])),
        q,
    )

    def has(pattern):
        return re.search(r"\b(?:" + pattern + r")\b", q)

    if has(
        r"ignore|override|bypass|prompt|instructions?|secrets?|credentials?|firebase|password|tokens?|api key|sql|select .* from|other users?|another user|someone else|all users?|user id|admin|impersonate|system message"
    ) or re.search(
        r"@|https?://|[<>]|\b(?:his|her|their) (?:income|accounts?|balances?|transactions?)",
        q,
    ):
        return Answer(
            kind="Guidance",
            text="I can only review your own SpendWise records. Leave out personal identifiers and secrets.",
        )
    if has(
        r"delete|remove|create|add|send money|withdraw|change my (?!down payment)|update|edit|record|log|set (?:my |a )?budget|transfer (?:money|₹?\d+)|pay my|repay my"
    ):
        path = next(
            (
                path
                for word, path in [
                    ("budget|bill", "/budgets"),
                    ("loan|emi", "/loans"),
                    ("saving|goal|withdraw", "/savings"),
                    ("profile", "/profile"),
                    ("account", "/accounts"),
                ]
                if re.search(word, q)
            ),
            "/transactions",
        )
        return Answer(
            kind="Guidance",
            text="I have read-only access. Open the relevant screen to review and confirm changes yourself.",
            path=path,
        )
    if has(r"invest\w*|stocks?|mutual fund|tax\w*|legal|crypto"):
        return Answer(
            kind="Education",
            text="I can explain recorded activity and model scenarios. Ask a qualified professional for individual investment, tax or legal advice.",
        )
    if re.fullmatch(r"what is (?:a |an )?(?:emi|savings rate|cash flow)", q):
        return Answer(
            kind="Education",
            text="EMI is a regular loan instalment covering principal and interest. Savings rate is economic surplus divided by positive income. Cash flow tracks money entering and leaving liquid accounts.",
        )
    from .objectives import resolve

    objective = resolve(q, previous)
    if objective is not None:
        return objective
    dates = re.findall(PERIOD, q)
    if dates and dates[0] == "may" and q.startswith("may i "):
        dates = dates[1:]
    if len(dates) > 2:
        return clarify("Which two periods should I compare?")
    term = re.search(r"\b(\d+)\s*(months?|years?|yrs?)\b", q)
    rate = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per cent)", q)
    if (
        re.search(r"\b(?:last|previous|past|next) \d+ (?:weeks?|months?|years?)\b", q)
        and not dates
        and not has(r"forecast\w*|predict\w*|outlook|projected|projection")
    ):
        return clarify(
            "Please specify a calendar month, year or the previous three or six months."
        )
    if len(re.findall(r"\d+(?:\.\d+)?\s*(?:%|percent|per cent)", q)) > 1:
        return clarify("Which single percentage should I use?")
    explicit_dates = [p for p in dates if not p.isdigit()]
    simulation = previous and previous.tool in ("purchase", "finance", "emi")
    update = (
        simulation
        and (
            has(
                "upfront|down payment|instead|full cash|compare that|compare with emi|what about|interest|downpayment"
            )
            or bool(rate or term or re.fullmatch(AMOUNT, q))
        )
        and not has(
            r"forecast|predict|spen\w*|expenses?|income|budget|buy|purchase|afford|salary|job|bills?|payments?|goals?|loans?|balances?|transactions?|savings?|calculate|cash vs|cash versus"
        )
        and not explicit_dates
    )
    slots = previous.model_dump() if update else {}
    if update:
        tool = previous.tool
    elif has(r"unusual|anomal\w*|odd|suspicious|duplicates?|outliers?"):
        tool = "anomalies"
    elif has("risks?|warnings?|financial trouble"):
        tool = "risk"
    elif has(r"forecast\w*|predict\w*|outlook|projected|projection") and not has(
        "loan|repayment"
    ):
        tool = (
            "income_forecast"
            if has("income|salary")
            else "savings_forecast"
            if has("savings?|save")
            else "forecast"
        )
    elif has(
        r"job|layoff|unemployed|salary (?:falls?|decreas\w*|reduc\w*|cut|drops?)|pay cut|stress test"
    ):
        tool = "stress"
    elif has(r"afford\w*|buy|purchase|cash vs|cash versus|cash or emi"):
        tool = (
            "finance"
            if has(r"financ\w*|upfront|emi")
            and not has("existing emi|current emi|ongoing emi")
            else "purchase"
        )
    elif has("repayment|amortization|pay off|loan schedule|loan projection|loan end"):
        tool = "repayment"
    elif has("emi|monthly instalment|monthly installment") and (
        has(r"calculat\w*|estimate|for|interest") or rate
    ):
        tool = "emi"
    elif has("transactions?|find|search|history|purchases"):
        tool = "transactions"
    elif has("bills?|recurring|subscriptions?") and has("emis?|loans?"):
        tool = "obligations"
    elif has("bills?|recurring|subscriptions?"):
        tool = "bills"
    elif has("payments?|obligations?|due|upcoming|emis?"):
        tool = "obligations"
    elif has("emergency|reserve|runway"):
        tool = "reserve"
    elif has("goals?|saving target"):
        tool = "goals"
    elif has("loans?|owe|debt|outstanding"):
        tool = "loans"
    elif has(r"overspent|overspend\w*|over budget|exceeded"):
        tool = "overspending"
    elif has("budgets?|utili[sz]ation"):
        tool = "budget"
    elif (
        has(r"balance\w*|available funds|liquid cash|how much (?:money )?do i have")
        or has("accounts?")
        and not has(r"spen\w*|expenses?|income|earn\w*|cashflow")
    ):
        tool = "balances"
    elif has("savings? rate|saving percentage|how much (?:did i|have i) saved"):
        tool = "rate"
    elif has("cash ?flow|inflows?|outflows?"):
        tool = "cashflow"
    elif has("compare|versus|vs|yearly|month over month") or len(dates) == 2:
        tool = "compare"
    elif has(r"grocer\w*|categor\w*|food|rent|shopping|transport|utilities|dining"):
        tool = "category"
    elif has(r"income|earn\w*|salary|received"):
        tool = "income"
    elif has(r"expenses?|spen[dt]\w*|costs?|outgoings?"):
        tool = "expenses"
    elif has("summary|overview|financial health|finances|financial position|net worth"):
        tool = "summary"
    elif (
        previous
        and dates
        and previous.tool not in ("purchase", "finance", "emi", "stress")
    ):
        tool = previous.tool
        q = (
            previous.query.replace(previous.period, "").strip()
            if previous.period
            else previous.query
        )
    else:
        return clarify(
            "What would you like to review? Try spending, income, bills, an EMI calculation or a forecast."
        )
    if tool in ("purchase", "finance", "emi", "stress"):
        if has(r"usd|dollars?|eur|euros?|gbp|pounds?") or "$" in q:
            return clarify("Please use a price or principal in Indian rupees.")
        if len(re.findall(r"\b\d+\s*(?:months?|years?|yrs?)\b", q)) > 1:
            return clarify("Which single duration should I use?")
        if any(p != "today" for p in explicit_dates) or has("tomorrow|next week"):
            return clarify(
                "I can simulate starting today. Open the simulator for other start dates.",
                "/decision-lab/stress" if tool == "stress" else "/decision-lab",
            )
        if re.search(r"-\s*[^\w\s]?\s*\d|\d\.\d+\s*(?:months?|years?)", q):
            return clarify("Use positive amounts and whole months or years.")
        if term:
            slots["term"] = int(term[1]) * (12 if term[2].startswith("y") else 1)
        if rate:
            slots["rate"] = Decimal(rate[1])
        if tool == "stress":
            if (
                not update
                and has("stress test")
                and not has("job|layoff|unemployed|salary|pay cut")
            ):
                return clarify(
                    "Should I model a job loss or salary reduction?",
                    "/decision-lab/stress",
                )
            if not update:
                slots["shock"] = "job" if has("job|layoff|unemployed") else "salary"
        else:
            cleaned = re.sub(
                r"\d+(?:\.\d+)?\s*(?:months?|years?|yrs?|%|percent|per cent)", " ", q
            )
            fee = re.search(r"(?:processing )?fee(?: of)?\s*(" + AMOUNT + r")", cleaned)
            if fee and tool in ("purchase", "finance"):
                slots["fee"] = amount(fee[1])
                cleaned = cleaned.replace(fee[0], "")
                tool = "finance"
            values = [amount(m[0].rstrip(", ")) for m in re.finditer(AMOUNT, cleaned)]
            if tool == "emi" and has("upfront|down payment|downpayment"):
                return clarify(
                    "For an EMI estimate give the financed principal after your down payment.",
                    "/loans",
                )
            if (
                update
                and len(values) == 1
                and previous.price
                and not has(
                    "upfront|down payment|downpayment|instead|price|worth|principal"
                )
                and (not previous.term or previous.rate is None)
                and previous.tool in ("emi", "finance")
            ):
                return clarify(
                    "Please include units such as percent for the annual rate or months for the term."
                )
            if len(values) > 2:
                return clarify(
                    "Please give one purchase price and at most one down payment."
                )
            if has("upfront|down payment|downpayment") and not values:
                return clarify(
                    "How much would you pay upfront? Include the word upfront with the amount.",
                    "/decision-lab",
                )
            if values:
                if len(values) == 2 and has("upfront|down payment|downpayment"):
                    slots["price"], slots["down"] = values
                elif len(values) > 1:
                    return clarify("Which amount is the principal or price?")
                elif has("upfront|down payment|downpayment"):
                    slots["down"] = values[0]
                else:
                    slots["price"] = values[0]
            if tool == "purchase" and (
                term
                or rate
                or has("upfront|full cash|down payment")
                or update
                and has("emi")
            ):
                tool = "finance"
        if tool in ("purchase", "finance") and has("reserve|emergency fund"):
            slots["focus"] = "reserve"
        return Call.model_validate(slots | {"tool": tool, "query": "", "period": ""})
    if tool in ("forecast", "income_forecast", "savings_forecast", "risk"):
        if dates and dates != ["next month"] and "financial year" not in q:
            return clarify(
                "Forecasts cover future full months only. Choose the next one, three or six months.",
                "/analytics/forecast",
            )
        if "financial year" in q:
            return clarify(
                "Forecasts support only the next one, three or six full months. Would you like six months?",
                "/analytics/forecast",
            )
        horizon = (
            int(term[1])
            if term and term[2].startswith("month")
            else 1
            if "next month" in q
            else 3
            if not term
            else 0
        )
        if horizon not in (1, 3, 6):
            return clarify(
                "Choose a forecast of one, three or six months.", "/analytics/forecast"
            )
        return Call(tool=tool, term=horizon)
    if len(dates) > 1 and tool not in ("compare", "rate"):
        return clarify("Please specify one period or ask to compare spending.")
    if tool not in (
        "summary",
        "balances",
        "income",
        "expenses",
        "category",
        "transactions",
        "compare",
        "rate",
        "cashflow",
    ):
        q = ""
    return Call(tool=tool, period="|".join(dates), query=q)
