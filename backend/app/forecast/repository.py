from app.budgets.repository import owned
from app.budgets.tables import bills, budgets, events, limits, prefs
from app.ledger.service import calculate
from app.ledger.tables import accounts, categories
from app.planning.repository import overview
from app.planning.service import ZERO


def snapshot(repo):
    plan = overview(repo)
    bank = repo.rows(accounts)
    entries = repo.entries()
    balances, _ = calculate(bank, entries)
    plan["card_due"] = sum(
        (
            max(ZERO, balances[k])
            for k, a in bank.items()
            if not a.archived and a.kind == "credit"
        ),
        ZERO,
    )
    plan["has_cash"] = any(not a.archived and a.kind != "credit" for a in bank.values())
    plan["names"] = {k: v.name for k, v in repo.rows(categories).items()}
    plan["entries"] = entries
    plan["bills"] = [b for b in owned(repo, bills) if not b.archived and not b.paused]
    plan["events"] = owned(repo, events)
    plan["budgets"] = {b.month: b for b in owned(repo, budgets) if not b.archived}
    plan["limits"] = {(v.budget, v.category): v.amount for v in owned(repo, limits)}
    plan["alerts"] = all(p.budget for p in owned(repo, prefs))
    return plan
