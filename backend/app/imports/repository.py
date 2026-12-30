from uuid import uuid4

import sqlalchemy as sa
from app.ledger.tables import imports, transactions


def history(repo, offset=0):
    return [
        dict(r)
        for r in repo.conn.execute(
            sa.select(
                imports.c.id,
                imports.c.account,
                imports.c.accepted,
                imports.c.total,
                imports.c.created_at,
            )
            .where(imports.c.uid == repo.uid)
            .order_by(imports.c.created_at.desc(), imports.c.id)
            .offset(offset)
            .limit(11)
        ).mappings()
    ]


def previous(repo, account, digest):
    return repo.conn.execute(
        imports.select().where(
            imports.c.uid == repo.uid,
            imports.c.account == account,
            imports.c.digest == digest,
        )
    ).first()


def candidates(repo, account, rows):
    t = transactions.c
    items = [row["entry"] for row in rows if "entry" in row]
    if not items:
        return []
    dates = [item["date"] for item in items]
    refs = {item["external_id"].lower() for item in items if item["external_id"]}
    return repo.conn.execute(
        sa.select(t.date, t.kind, t.description, t.amount, t.external_id).where(
            t.uid == repo.uid,
            t.account == account,
            ~t.archived,
            sa.or_(
                t.date.between(min(dates), max(dates)),
                sa.func.lower(t.external_id).in_(refs),
            ),
        )
    ).mappings()


def save(repo, account, digest, entries, total, numbers, prior):
    batch = prior.id if prior else uuid4()
    accepted = sorted((prior.accepted_rows if prior else []) + numbers)
    if prior:
        repo.conn.execute(
            imports.update()
            .where(imports.c.uid == repo.uid, imports.c.id == batch)
            .values(accepted=len(accepted), accepted_rows=accepted)
        )
    else:
        repo.conn.execute(
            imports.insert().values(
                uid=repo.uid,
                id=batch,
                account=account,
                digest=digest,
                accepted=len(entries),
                accepted_rows=accepted,
                total=total,
            )
        )
    records = [
        dict(entry, id=uuid4(), uid=repo.uid, account=account, import_id=batch)
        for entry in entries
    ]
    for start in range(0, len(records), 500):
        repo.conn.execute(transactions.insert().values(records[start : start + 500]))
    return batch
