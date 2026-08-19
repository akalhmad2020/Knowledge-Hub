import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router as api_v1_router
from app.core.config import get_settings


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
)


# =====================================================================
# APPLICATION LOGGING
# =====================================================================


@app.on_event("startup")
async def configure_application_logging() -> None:
    """
    Configure application logging after Uvicorn initializes its
    logging configuration.

    Uvicorn defaults to WARNING for the root logger in the current
    setup, while our performance instrumentation uses INFO.
    """

    app_logger = logging.getLogger("app")

    app_logger.setLevel(logging.INFO)

    # Make sure application loggers propagate to Uvicorn's handler.
    app_logger.propagate = True


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://172.22.50.78:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(
    api_v1_router,
    prefix=settings.api_v1_prefix,
)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
    }
    