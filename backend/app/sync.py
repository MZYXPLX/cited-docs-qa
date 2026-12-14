"""The help centre: what is in the library from it, and syncing it, on request or on a schedule.

One sync runs at a time. How the latest one went is kept in the API process, so it reads "idle"
again after a restart; what was indexed is in the database. A sync indexes new and changed
pages, skips unchanged ones by their hash, and removes pages the sitemap no longer lists.
"""

import asyncio
import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.access import Reader, visible_to
from app.config import Settings
from app.crawl import CrawlError, PoliteClient
from app.ingest import Ingestor, ingest_sitemap
from app.models import Document
from app.schemas import HelpCentreSource

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SyncJob:
    state: Literal["idle", "running", "done", "failed"] = "idle"
    new_pages: int = 0
    failed_pages: int = 0
    reason: str | None = None
    removed_pages: int = 0


class Syncer:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.job = SyncJob()

    def start(self) -> bool:
        """Claim the next sync. False when one is already running."""
        with self._lock:
            if self.job.state == "running":
                return False
            self.job = SyncJob("running")
            return True

    def run(self, ingestor: Ingestor, client: PoliteClient, settings: Settings) -> None:
        new = failed = removed = 0
        try:
            for outcome in ingest_sitemap(
                ingestor,
                client,
                settings.help_centre_sitemap_url,
                max_pages=settings.crawler_max_pages,
                prefix=settings.help_centre_prefix,
            ):
                new += outcome.status == "added"
                failed += outcome.status == "failed"
                removed += outcome.status == "removed"
                self.job = SyncJob("running", new, failed, removed_pages=removed)
        except CrawlError as error:  # the sitemap itself could not be read
            self.job = SyncJob("failed", new, failed, str(error), removed)
        except Exception:
            logger.exception("The help-centre sync failed")
            reason = "The sync stopped. See the server log."
            self.job = SyncJob("failed", new, failed, reason, removed)
        else:
            self.job = SyncJob("done", new, failed, removed_pages=removed)


async def sync_every(
    seconds: float,
    syncer: Syncer,
    ingestor: Callable[[], Ingestor],
    settings: Settings,
) -> None:
    """Sync the help centre every `seconds` until cancelled. A turn that finds a sync already
    running, or cannot index (a key is missing), is skipped and logged."""
    while True:
        await asyncio.sleep(seconds)
        try:
            indexer = ingestor()
        except Exception as error:
            logger.error("The scheduled sync was skipped: %s", error)
            continue
        if not syncer.start():
            logger.info("The scheduled sync was skipped: one is already running")
            continue
        await asyncio.to_thread(syncer.run, indexer, PoliteClient(settings), settings)
        job = syncer.job
        logger.info(
            "Scheduled sync %s: %d new, %d failed, %d removed",
            job.state,
            job.new_pages,
            job.failed_pages,
            job.removed_pages,
        )


def help_centre(session: Session, settings: Settings, reader: Reader) -> HelpCentreSource:
    """The pages found and the last sync are read from the library, so they outlast a restart.
    Only pages the person may read are counted."""
    address = settings.help_centre_sitemap_url
    every = settings.help_centre_sync_minutes or None
    if not address:
        return HelpCentreSource(
            sitemap_url=None, pages_found=0, last_synced_at=None, sync_every_minutes=None
        )
    parts = urlsplit(address)
    pages, synced = session.execute(
        select(func.count(), func.max(Document.synced_at)).where(
            Document.kind == "help-page",
            Document.url.startswith(f"{parts.scheme}://{parts.netloc}/", autoescape=True),
            visible_to(reader, Document.id),
        )
    ).one()
    return HelpCentreSource(
        sitemap_url=address, pages_found=pages, last_synced_at=synced, sync_every_minutes=every
    )
