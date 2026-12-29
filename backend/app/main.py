import logging
from contextlib import asynccontextmanager
from typing import Annotated

from app.config import Settings
from app.health.service import Health, check_health
from app.infrastructure.database import database_engine
from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import Engine
from starlette.exceptions import HTTPException

log = logging.getLogger("uvicorn.error")
public = APIRouter(prefix="/api/v1")


def get_engine(request: Request) -> Engine | None:
    return request.app.state.engine


@public.get("/health", responses={503: {"model": Health}})
def health(response: Response, engine: Annotated[Engine | None, Depends(get_engine)]) -> Health:
    result = check_health(engine)
    response.headers["Cache-Control"] = "no-store"
    if result.status == "degraded":
        response.status_code = 503
    return result


def error(code: int, message: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=code)


def create_app(settings: Settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.engine = database_engine(settings)
        try:
            yield
        finally:
            if application.state.engine is not None:
                application.state.engine.dispose()

    api = FastAPI(title="SpendWise", version="1.0", lifespan=lifespan)
    api.add_middleware(CORSMiddleware, allow_origins=settings.origins,
                       allow_methods=["GET"], allow_headers=["Authorization", "Content-Type"])

    @api.middleware("http")
    async def guard(request: Request, call_next):
        # Fail closed until verified Firebase dependencies protect private routes.
        if request.url.path not in {"/api/v1/health", "/openapi.json", "/docs",
                                    "/docs/oauth2-redirect", "/redoc"}:
            return error(404, "Not found")
        try:
            return await call_next(request)
        except Exception:  # noqa: BLE001 - last boundary for unexpected errors, never log payloads
            log.error("Unhandled request failure")
            return error(500, "Internal error")

    @api.exception_handler(HTTPException)
    async def http_error(request, exc):
        return error(exc.status_code, "Request rejected")

    @api.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return error(422, "Invalid request")

    api.include_router(public)
    return api


app = create_app(Settings())
