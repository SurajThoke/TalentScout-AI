from contextlib import asynccontextmanager
import logging
import os

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api.bounds import RequestBounds
from app.api.errors import Conflict
from app.api.router import router
from app.config import Settings
from app.schemas.api import Problem
from app.services.run_manager import Manager


def create_app(settings: Settings):
    @asynccontextmanager
    async def lifespan(app):
        app.state.manager = Manager(settings)
        try:
            yield
        finally:
            await app.state.manager.shutdown()

    app = FastAPI(title="TalentScout AI", lifespan=lifespan, version="1.0")
    app.add_middleware(RequestBounds)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(url).rstrip("/") for url in settings.allowed_origins],
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Last-Event-ID", "Idempotency-Key", "X-Client-Session"],
        expose_headers=["Content-Disposition"],
    )

    @app.exception_handler(Conflict)
    async def conflict(request, exc):
        return JSONResponse(exc.problem.model_dump(), exc.status)

    @app.exception_handler(HTTPException)
    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        error = Problem(code="invalid_request", message="Check request path, fields and headers.")
        return JSONResponse(error.model_dump(), getattr(exc, "status_code", 422))

    @app.exception_handler(Exception)
    async def internal(request, exc):
        logging.getLogger(__name__).error("Request failed (%s)", type(exc).__name__)
        return JSONResponse(Problem(code="internal", message="Internal error.").model_dump(), 500)

    app.get("/api/health")(health)
    app.include_router(router)
    generate_schema = app.openapi

    def openapi():
        schema = generate_schema()
        response = schema["paths"]["/api/v1/runs/{run_id}/events"]["get"]["responses"]["200"]
        content = response["content"]
        if "application/json" in content:
            content["text/event-stream"]["x-event-data"] = content.pop("application/json")["schema"]
        return schema

    app.openapi = openapi
    return app


def health() -> dict[str, str]:
    return {"status": "ok"}


settings = Settings(public_demo=True, _env_file=None) if os.getenv("RENDER") else Settings()
app = create_app(settings)
