from contextlib import contextmanager

from app.identity.authentication import Admin, Owner, SignedIn
from app.identity.profile import Profile
from app.identity.repository import Conflict, Profiles
from fastapi import APIRouter, HTTPException, Request
from firebase_admin import auth
from firebase_admin.exceptions import FirebaseError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm.exc import NoResultFound

router = APIRouter(prefix="/api/v1", tags=["Identity"])


@contextmanager
def repository(request: Request, uid: str):
    engine = request.app.state.engine
    if engine is None:
        raise HTTPException(503)
    try:
        with engine.begin() as connection:
            yield Profiles(connection, uid)
    except (Conflict, IntegrityError) as exc:
        raise HTTPException(409) from exc
    except NoResultFound as exc:
        raise HTTPException(404) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(503) from exc


@router.post("/me/sync")
def sync(request: Request, owner: Owner) -> Profile:
    with repository(request, owner.uid) as profiles:
        return profiles.sync(owner.email)


@router.get("/me")
def read(request: Request, owner: Owner) -> Profile:
    with repository(request, owner.uid) as profiles:
        return profiles.read()


@router.put("/me")
def save(request: Request, owner: Owner, profile: Profile) -> Profile:
    # PUT replaces a whole snapshot. Never silently overwrite omitted values with defaults.
    if profile.model_fields_set != set(Profile.model_fields):
        raise HTTPException(422)
    with repository(request, owner.uid) as profiles:
        try:
            return profiles.save(profile)
        except ValueError as exc:
            raise HTTPException(422) from exc


@router.post("/auth/logout", status_code=204)
def logout(identity: SignedIn, app: Admin) -> None:
    try:
        auth.revoke_refresh_tokens(identity.uid, app=app)
    except FirebaseError as exc:
        raise HTTPException(503) from exc
