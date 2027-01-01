from contextlib import contextmanager
from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from app.identity.tables import profiles, users
from app.planning.tables import payments
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from .tables import accounts, categories, transactions


class Ledger:
    def __init__(self, conn, uid, *, read_only=False):
        self.conn = conn
        self.uid = uid
        # Serialize checks and mutations for one owner, including concurrent partial refunds.
        scope = (
            sa.select(profiles.c.timezone)
            .join(users, users.c.uid == profiles.c.uid)
            .where(users.c.uid == uid, users.c.verified)
        )
        self.timezone = conn.scalar(scope if read_only else scope.with_for_update(of=users))
        if not self.timezone:
            raise HTTPException(403)

    def rows(self, table):
        return {
            r.id: r
            for r in self.conn.execute(
                table.select().where(table.c.uid == self.uid)
            ).mappings()
        }

    def defaults(self):
        if not self.conn.scalar(
            sa.select(categories.c.id)
            .where(categories.c.uid == self.uid, categories.c.builtin)
            .limit(1)
        ):
            for kind, names in {
                "income": ["Salary", "Business", "Interest", "Other income"],
                "expense": [
                    "Food",
                    "Housing",
                    "Transport",
                    "Health",
                    "Shopping",
                    "Utilities",
                    "Other expense",
                ],
            }.items():
                for name in names:
                    self.conn.execute(
                        categories.insert().values(
                            uid=self.uid, id=uuid4(), kind=kind, name=name, builtin=True
                        )
                    )

    def save(self, table, key, revision, data=None):
        if data and table in (transactions, accounts):
            posted = data["date" if table is transactions else "as_of"]
            if posted > datetime.now(ZoneInfo(self.timezone)).date():
                raise HTTPException(422)
        self.defaults()
        old = (
            self.conn.execute(
                table.select().where(table.c.uid == self.uid, table.c.id == key)
            )
            .mappings()
            .first()
        )
        if old and (old.archived or old.get("builtin")):
            raise HTTPException(409)
        if revision == 0 and old and data and all(old[k] == v for k, v in data.items()):
            return {"revision": old.revision}
        if not old and (revision or data is None):
            raise HTTPException(404)
        if old and (old.revision != revision or data and data["kind"] != old.kind):
            raise HTTPException(409)
        if table is transactions:
            self.validate_entry(key, data, old)
        if old:
            self.conn.execute(
                table.update()
                .where(table.c.uid == self.uid, table.c.id == key)
                .values(
                    **(data or {"archived": True}),
                    revision=revision + 1,
                    updated_at=sa.func.now(),
                )
            )
        else:
            self.conn.execute(table.insert().values(uid=self.uid, id=key, **data))
        return {"revision": revision + 1}

    def entries(self):
        t = transactions.c
        p = payments.c
        query = (
            sa.select(transactions, p.principal, p.interest)
            .outerjoin(payments, sa.and_(t.uid == p.uid, t.id == p.entry))
            .where(t.uid == self.uid, ~t.archived)
        )
        return self.conn.execute(query).mappings().all()

    def validate_entry(self, key, data, old):
        if (old or data and data.get("original")) and self.conn.scalar(
            sa.select(payments.c.id).where(
                payments.c.uid == self.uid,
                payments.c.entry.in_([key, (data or {}).get("original")]),
            )
        ):
            raise HTTPException(409)
        t = transactions.c
        references = [t.original == key]
        if data and data.get("original"):
            references.extend(
                [t.id == data["original"], t.original == data["original"]]
            )
        rows = self.conn.execute(
            transactions.select().where(
                t.uid == self.uid, ~t.archived, sa.or_(*references)
            )
        ).all()
        linked = [t for t in rows if t.original == key]
        if linked and (
            not data
            or data["account"] != old.account
            or data["category"] != old.category
            or data["date"] > min(t.date for t in linked)
            or data["amount"] < sum(t.amount for t in linked)
        ):
            raise HTTPException(409)
        if old:
            from app.budgets.tables import events

            link = events.c.uid == self.uid, events.c.entry == key
            if data is None:
                self.conn.execute(events.delete().where(*link))
            elif (
                data["category"] != old.category or data["account"] != old.account
            ) and self.conn.scalar(sa.select(events.c.bill).where(*link)):
                raise HTTPException(409)
        if data is None:
            return
        owned = self.rows(accounts)
        for field in ("account", "destination"):
            ref = data[field]
            if ref:
                if ref not in owned:
                    raise HTTPException(404)
                if owned[ref].archived and not (old and old[field] == ref):
                    raise HTTPException(409)
        if data["kind"] == "refund":
            if old and old.original != data["original"]:
                raise HTTPException(409)
            original = next(
                (t for t in rows if t.id == data["original"] and t.kind == "expense"),
                None,
            )
            if not original:
                raise HTTPException(404)
            if (
                data["date"] < original.date
                or data["account"] != original.account
                or data["category"] != original.category
            ):
                raise HTTPException(422)
            refunded = sum(
                t.amount for t in rows if t.original == original.id and t.id != key
            )
            if refunded + data["amount"] > original.amount:
                raise HTTPException(409)
        elif data["category"]:
            cat = self.rows(categories).get(data["category"])
            if not cat:
                raise HTTPException(404)
            if (
                cat.kind != data["kind"]
                or cat.archived
                and not (old and old.category == cat.id)
            ):
                raise HTTPException(422)


@contextmanager
def repository(request, owner, *, read_only=False):
    engine = request.app.state.engine
    if engine is None:
        raise HTTPException(503)
    try:
        with engine.begin() as conn:
            if read_only:
                conn.exec_driver_sql("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                conn.exec_driver_sql("SET LOCAL statement_timeout = '5s'")
            yield Ledger(conn, owner.uid, read_only=read_only)
    except IntegrityError as exc:
        raise HTTPException(409) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(503) from exc
