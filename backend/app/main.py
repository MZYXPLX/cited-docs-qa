"""The API application.

There is no sign-in: each request names a demo person in a header (D12), which anyone can
change, so it must not be reachable from the public internet. What it does have keeps other web
pages in the same browser from using it: the front end's origin is the only one allowed to read
its replies, and no other origin may change anything.
"""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError
from sqlalchemy.orm import Session

from app import api, api_evals, api_library, api_settings
from app.access import HEADER
from app.config import WebSettings, get_settings
from app.db import get_session
from app.sync import sync_every

logger = logging.getLogger(__name__)

ORIGINS = WebSettings().origins()
_SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()  # Stop at start-up if a required setting is missing.
    schedule = None
    if settings.help_centre_sync_minutes and settings.help_centre_sitemap_url:
        logger.info("Syncing the help centre every %d minutes", settings.help_centre_sync_minutes)
        schedule = asyncio.create_task(
            sync_every(
                settings.help_centre_sync_minutes * 60,
                api_library.get_syncer(),
                api_library.make_ingestor,
                settings,
            )
        )
    yield
    if schedule is not None:
        schedule.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await schedule


app = FastAPI(title="cited-docs-qa", lifespan=lifespan)
for module in (api, api_library, api_evals, api_settings):
    app.include_router(module.router)


@app.middleware("http")
async def refuse_writes_from_elsewhere(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """A browser names the page's origin on every write, including the uploads that it sends
    without asking first. Programs that are not browsers send none."""
    origin = request.headers.get("origin")
    own = f"{request.url.scheme}://{request.url.netloc}"
    if request.method not in _SAFE_METHODS and origin and origin not in (*ORIGINS, own):
        return JSONResponse({"detail": "This origin may not make changes."}, status_code=403)
    return await call_next(request)


# Added last, so that it wraps the check above.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ORIGINS,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["content-type", HEADER],
)


@app.exception_handler(OperationalError)
async def database_unreachable(request: Request, error: OperationalError) -> JSONResponse:
    logger.error("The database could not be reached: %s", type(error.orig).__name__)
    return JSONResponse(
        {"detail": "The database is not reachable."},
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
    )


class Health(BaseModel):
    status: Literal["ok", "error"]
    db: Literal["ok", "error"]


@app.get("/health", responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": Health}})
def health(response: Response, session: Annotated[Session, Depends(get_session)]) -> Health:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Database health check failed")
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return Health(status="error", db="error")
    return Health(status="ok", db="ok")
