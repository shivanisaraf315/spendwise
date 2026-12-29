import os
from dataclasses import dataclass
from typing import Annotated

import firebase_admin
from app.config import Settings
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from firebase_admin import auth, credentials
from firebase_admin.exceptions import FirebaseError
from google.auth.exceptions import GoogleAuthError
from pydantic import EmailStr, TypeAdapter, ValidationError
from requests.exceptions import RequestException


@dataclass(frozen=True)
class Identity:
    uid: str
    email: str
    verified: bool


def initialize(settings: Settings):
    if not settings.firebase_project_id or not settings.google_application_credentials:
        return None
    if os.getenv("FIREBASE_AUTH_EMULATOR_HOST"):
        return None
    try:
        certificate = credentials.Certificate(settings.google_application_credentials.get_secret_value())
        if certificate.project_id != settings.firebase_project_id:
            return None
        return firebase_admin.initialize_app(
            certificate, {"projectId": settings.firebase_project_id, "httpTimeout": 10},
            name="spendwise",
        )
    except (ValueError, OSError, GoogleAuthError):
        return None


def admin(request: Request):
    app = request.app.state.firebase
    if app is None:
        raise HTTPException(503)
    return app


bearer = HTTPBearer(auto_error=False)
Admin = Annotated[firebase_admin.App, Depends(admin)]


def authenticate(
    request: Request,
    token: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> Identity:
    if not token or len(token.credentials) > 8192:
        raise HTTPException(401)
    try:
        claims = auth.verify_id_token(token.credentials, app=admin(request), check_revoked=True)
        email = TypeAdapter(EmailStr).validate_python(claims.get("email")).lower()
        return Identity(claims["uid"], email, claims.get("email_verified") is True)
    except auth.CertificateFetchError as exc:
        raise HTTPException(503) from exc
    except (auth.InvalidIdTokenError, auth.RevokedIdTokenError, auth.UserDisabledError,
            auth.UserNotFoundError, ValidationError, ValueError, KeyError) as exc:
        raise HTTPException(401) from exc
    except (FirebaseError, GoogleAuthError, RequestException) as exc:
        raise HTTPException(503) from exc


SignedIn = Annotated[Identity, Depends(authenticate)]


def verified(identity: SignedIn) -> Identity:
    if not identity.verified:
        raise HTTPException(403)
    return identity


Owner = Annotated[Identity, Depends(verified)]
