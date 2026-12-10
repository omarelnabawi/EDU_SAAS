"""FastAPI application factory."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.admin import admin_router
from app.api.dev import router as dev_router
from app.core.db import Database
from app.core.errors import ApiError
from app.core.settings import Settings, get_settings
from app.modules.conversations.router import (
    conversation_router,
)
from app.modules.conversations.router import (
    lesson_router as conversation_lesson_router,
)
from app.modules.curriculum.router import router as curriculum_router
from app.modules.identity.router import router as identity_router
from app.modules.tutor.provider import build_provider

logger = logging.getLogger("edu_saas")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    # Query-level logging can contain message text and PII. Drivers stay quiet
    # unless database echo is explicitly enabled for local debugging.
    logging.getLogger("aiosqlite").setLevel(
        logging.DEBUG if settings.database_echo else logging.WARNING
    )
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if settings.database_echo else logging.WARNING
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        app.state.db = Database(settings)
        app.state.provider = build_provider(settings)
        logger.info(
            "edu_saas started env=%s auth=%s ai=%s",
            settings.app_env,
            settings.auth_mode,
            settings.ai_provider,
        )
        try:
            yield
        finally:
            await app.state.db.dispose()

    app = FastAPI(
        title="EDU_SAAS API",
        version="0.1.0",
        description="Student text-based learning experience (MVP).",
        lifespan=lifespan,
    )
    app.state.settings = settings

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.effective_cors_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(ApiError)
    async def _api_error_handler(_request: Request, exc: ApiError) -> JSONResponse:
        headers = {}
        if exc.retry_after:
            headers["Retry-After"] = str(exc.retry_after)
        error: dict = {"code": exc.code, "message": exc.message}
        if exc.details:
            error["details"] = exc.details
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": error},
            headers=headers or None,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "بيانات الطلب غير صالحة.",
                    "details": exc.errors()[:5],
                }
            },
        )

    @app.get("/health", tags=["system"])
    async def health() -> dict:
        return {"status": "ok", "env": settings.app_env}

    prefix = settings.api_prefix
    app.include_router(identity_router, prefix=prefix)
    app.include_router(curriculum_router, prefix=prefix)
    app.include_router(conversation_lesson_router, prefix=prefix)
    app.include_router(conversation_router, prefix=prefix)
    app.include_router(dev_router, prefix=prefix)
    app.include_router(admin_router, prefix=prefix)

    return app


app = create_app()
