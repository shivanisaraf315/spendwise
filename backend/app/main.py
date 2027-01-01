import logging
from contextlib import asynccontextmanager
from typing import Annotated

import firebase_admin
from app.analytics.routes import router as analytics_router
from app.assistant.routes import router as assistant_router
from app.budgets.routes import router as budget_router
from app.config import Settings
from app.forecast.routes import router as forecast_router
from app.health.service import Health, check_health
from app.identity.authentication import initialize
from app.identity.routes import router
from app.imports.routes import router as imports_router
from app.infrastructure.database import database_engine
from app.ledger.routes import router as ledger_router
from app.planning.routes import router as planning_router
from app.purchases.routes import router as purchase_router
from app.reports.routes import router as reports_router
from app.stress.routes import router as stress_router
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
        application.state.ollama_model = settings.ollama_model
        application.state.engine = database_engine(settings)
        if application.state.engine is not None:
            application.state.engine.update_execution_options(schema_translate_map={None: "public"})
        application.state.firebase = initialize(settings)
        try:
            yield
        finally:
            if application.state.firebase is not None:
                firebase_admin.delete_app(application.state.firebase)
            if application.state.engine is not None:
                application.state.engine.dispose()

    api = FastAPI(title="SpendWise", version="1.0", lifespan=lifespan)
    api.add_middleware(CORSMiddleware, allow_origins=settings.origins,
                       allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"])

    @api.middleware("http")
    async def guard(request: Request, call_next):
        try:
            response = await call_next(request)
            response.headers["Cache-Control"] = "private, no-store" if request.url.path.startswith("/api/v1/reports") else "no-store"
            return response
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
    api.include_router(router)
    api.include_router(ledger_router)
    api.include_router(analytics_router)
    api.include_router(imports_router)
    api.include_router(planning_router)
    api.include_router(purchase_router)
    api.include_router(stress_router)
    api.include_router(budget_router)
    api.include_router(forecast_router)
    api.include_router(reports_router)
    api.include_router(assistant_router)
    return api


app = create_app(Settings())
