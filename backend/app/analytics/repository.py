import sqlalchemy as sa
from app.ledger.tables import accounts, transactions
from app.planning.tables import payments


def financial_entries():
    t = transactions.c
    p = payments.c
    return (
        sa.select(
            transactions,
            sa.func.coalesce(p.principal, 0).label("principal"),
            p.interest,
        )
        .outerjoin(payments, sa.and_(t.uid == p.uid, t.id == p.entry))
        .subquery()
    )


def daily_activity(repo, start, end, account, category):
    entries = financial_entries()
    t = entries.c
    filters = [t.uid == repo.uid, ~t.archived, t.date.between(start, end)]
    if account:
        filters.append(sa.or_(t.account == account, t.destination == account))
    if category:
        filters.append(t.category == category)
    query = (
        sa.select(
            t.date,
            sa.func.sum(
                sa.case((t.kind == "expense", t.amount - t.principal), else_=0)
            ).label("expenses"),
            sa.func.sum(sa.case((t.kind == "refund", t.amount), else_=0)).label(
                "refunds"
            ),
        )
        .where(*filters)
        .group_by(t.date)
        .order_by(t.date)
    )
    return repo.conn.execute(query).all()


def aggregates(repo, start, end, previous, account, category, *, include_recent=True):
    """Keep each group on one side of both account cutoffs and each period boundary."""
    entries = financial_entries()
    t = entries.c
    source = accounts.alias("source")
    target = accounts.alias("target")
    eligible = [t.uid == repo.uid, ~t.archived, t.date <= end]
    if account:
        eligible.append(sa.or_(t.account == account, t.destination == account))
    dimensions = [t.kind, t.account, t.destination, t.category]
    query = (
        sa.select(
            *dimensions,
            sa.func.sum(t.amount).label("amount"),
            sa.func.count().label("size"),
            sa.func.min(t.date).label("first"),
            sa.func.max(t.date).label("date"),
            sa.func.sum(t.principal).label("principal"),
            sa.func.max(t.amount - t.principal).label("peak"),
        )
        .select_from(
            entries.join(
                source, sa.and_(source.c.uid == t.uid, source.c.id == t.account)
            ).outerjoin(
                target, sa.and_(target.c.uid == t.uid, target.c.id == t.destination)
            )
        )
        .where(*eligible)
        .group_by(
            *dimensions,
            sa.func.date_trunc("month", t.date),
            t.date >= start,
            t.date >= previous,
            t.date > source.c.as_of,
            t.date > target.c.as_of,
        )
    )
    groups = repo.conn.execute(query).all()
    if not include_recent:
        return groups, []
    if category:
        eligible.append(t.category == category)
    recent = (
        repo.conn.execute(
            sa.select(
                t.id,
                t.date,
                t.account,
                t.kind,
                t.amount,
                t.description,
                t.category,
                t.destination,
                t.interest,
            )
            .where(*eligible, t.date >= start)
            .order_by(t.date.desc(), t.id.desc())
            .limit(5)
        )
        .mappings()
        .all()
    )
    return groups, [dict(row) for row in recent]
