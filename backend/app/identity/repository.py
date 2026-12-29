from app.identity.profile import Profile
from app.identity.tables import profiles, users
from sqlalchemy import Connection, func, select, update
from sqlalchemy.dialects.postgresql import insert


class Conflict(Exception):
    """Stale or missing profile."""


class Profiles:
    def __init__(self, connection: Connection, uid: str):
        self.db = connection
        self.uid = uid

    def sync(self, email: str) -> Profile:
        user = insert(users).values(uid=self.uid, email=email, verified=True)
        self.db.execute(user.on_conflict_do_update(
            index_elements=[users.c.uid],
            set_={"email": email, "verified": True, "updated_at": func.now()},
            where=users.c.email != email,
        ))
        self.db.execute(insert(profiles).values(
            uid=self.uid, **Profile().model_dump()
        ).on_conflict_do_nothing(index_elements=[profiles.c.uid]))
        return self.read()

    def read(self) -> Profile:
        fields = [profiles.c[name] for name in Profile.model_fields]
        record = self.db.execute(select(*fields).where(profiles.c.uid == self.uid)).mappings().one()
        return Profile.model_validate(dict(record))

    def save(self, value: Profile) -> Profile:
        value.validate_date()
        changes = value.model_dump(exclude={"revision"})
        result = self.db.execute(update(profiles).where(
            profiles.c.uid == self.uid, profiles.c.revision == value.revision,
            True if value.completed else profiles.c.completed.is_(False),
        ).values(**changes, revision=value.revision + 1, updated_at=func.now()))
        if result.rowcount != 1:
            raise Conflict
        return self.read()
