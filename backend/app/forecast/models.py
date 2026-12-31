"""Small-sample monthly estimates. Every fold fits on its own prefix."""

from decimal import Decimal
from statistics import median

from app.planning.service import ZERO, cash


def average(xs):
    return sum(xs, ZERO) / len(xs)


def predict(method, xs, step=1):
    if method == "Last month":
        value = xs[-1]
    elif method == "Mean":
        value = average(xs)
    elif method == "Three-month mean":
        value = average(xs[-3:])
    elif method == "Median":
        value = median(xs)
    elif method == "Last year":
        value = xs[-13 + step]
    elif method == "Linear trend":
        center = Decimal(len(xs) - 1) / 2
        slope = sum((i - center) * x for i, x in enumerate(xs)) / sum(
            (i - center) ** 2 for i in range(len(xs))
        )
        value = average(xs) + slope * (center + step)
    else:
        raise ValueError("Unknown model")
    return cash(max(ZERO, value))


def scores(actual, estimated):
    errors = [abs(a - b) for a, b in zip(actual, estimated, strict=True)]
    volume = sum(map(abs, actual), ZERO)
    return {
        "mae": cash(average(errors)),
        "rmse": cash(average([e * e for e in errors]).sqrt()),
        "wape": cash(sum(errors) * 100 / volume) if volume else None,
    }


def fit(series, horizon):
    xs = []
    for value in reversed(series):
        if value is None:
            break
        xs.append(value)
    xs.reverse()
    n = len(xs)
    result = {
        "months": n,
        "folds": 0,
        "scores": {},
        "method": None,
        "values": [None] * horizon,
        "pattern": None,
    }
    if n < 3:
        return result
    candidates = ["Median", "Last month", "Mean", "Three-month mean"]
    start = max(3, n - 12)
    if n >= 9:
        candidates.append("Linear trend")
        start = max(start, 6)
    if n >= 36:
        candidates.append("Last year")
    metrics = {}
    chosen = "Median"
    if n > 3:
        for method in candidates:
            estimates = [predict(method, xs[:i]) for i in range(start, n)]
            metrics[method] = scores(xs[start:], estimates)
        chosen = min(candidates, key=lambda k: (metrics[k]["mae"], metrics[k]["rmse"]))
    pattern = None
    if n >= 6:
        before, after = average(xs[-6:-3]), average(xs[-3:])
        if before and abs(after - before) >= abs(before) * Decimal("0.1"):
            pattern = (
                "Recent three-month average "
                + ("rose" if after > before else "fell")
                + " at least 10% versus the preceding three."
            )
    if chosen == "Last year":
        pattern = "Annual repetition beat both simple baselines across twelve held-out months."
    result.update(
        method=chosen,
        folds=n - start,
        scores=metrics,
        values=[predict(chosen, xs, i + 1) for i in range(horizon)],
        pattern=pattern,
    )
    return result
