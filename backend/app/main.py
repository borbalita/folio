import uuid
from dataclasses import dataclass
from typing import Annotated

import structlog
from fastapi import Depends, FastAPI, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.chat import router as chat_router
from app.api.demo import router as demo_router
from app.api.finance import router as finance_router
from app.api.memories import router as memories_router
from app.api.news import router as news_router
from app.api.phone import router as phone_router
from app.api.speech import router as speech_router
from app.auth.dependencies import CurrentUser, get_current_user
from app.auth.email_access import agents_for
from app.config import settings
from app.logging import configure_logging
from app.observability import configure_tracing, shutdown_tracing
from app.phone.session import CallLimiter

configure_logging()
configure_tracing()
log = structlog.get_logger(__name__)


def docs_urls(environment: str) -> dict[str, str | None]:
    """The docs map the whole API surface, so only a local run serves them."""
    if environment == "local":
        return {
            "docs_url": "/docs",
            "redoc_url": "/redoc",
            "openapi_url": "/openapi.json",
        }
    return {"docs_url": None, "redoc_url": None, "openapi_url": None}


app = FastAPI(title="Document Copilot API", **docs_urls(settings.environment))


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> Response:
    if isinstance(exc, StarletteHTTPException):
        return await http_exception_handler(request, exc)
    if isinstance(exc, RequestValidationError):
        return await request_validation_exception_handler(request, exc)
    log.exception("unhandled_error", error=str(exc))
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["x-vercel-ai-ui-message-stream"],
)

app.include_router(chat_router)
app.include_router(finance_router)
app.include_router(memories_router)
app.include_router(demo_router)
app.include_router(news_router)
app.include_router(phone_router)
app.include_router(speech_router)
app.state.phone_call_limiter = CallLimiter(per_hour=settings.phone_calls_per_hour)
app.state.voice_session_limiter = CallLimiter(per_hour=settings.phone_calls_per_hour)


@app.on_event("startup")
async def on_startup() -> None:
    log.info("application_started", title=app.title)


@app.on_event("shutdown")
async def on_shutdown() -> None:
    shutdown_tracing()


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@dataclass(frozen=True, slots=True)
class Me:
    id: uuid.UUID
    email: str
    agents: list[str]


@app.get("/me")
async def me(user: Annotated[CurrentUser, Depends(get_current_user)]) -> Me:
    return Me(id=user.id, email=user.email, agents=await agents_for(user))


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
