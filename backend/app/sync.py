"""The help centre: what is in the library from it, and syncing it on request.

One sync runs at a time. How the latest one went is kept in the API process, so it reads "idle"
again after a restart; what was indexed is in the database.
"""

import logging
import threading
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

from sqlalchemy import func, select
from sqlalchemy.orm import Session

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
        new = failed = 0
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
                self.job = SyncJob("running", new, failed)
        except CrawlError as error:  # the sitemap itself could not be read
            self.job = SyncJob("failed", new, failed, str(error))
        except Exception:
            logger.exception("The help-centre sync failed")
            self.job = SyncJob("failed", new, failed, "The sync stopped. See the server log.")
        else:
            self.job = SyncJob("done", new, failed)


def help_centre(session: Session, settings: Settings) -> HelpCentreSource:
    """The pages found and the last sync are read from the library, so they outlast a restart."""
    address = settings.help_centre_sitemap_url
    if not address:
        return HelpCentreSource(sitemap_url=None, pages_found=0, last_synced_at=None)
    parts = urlsplit(address)
    pages, synced = session.execute(
        select(func.count(), func.max(Document.synced_at)).where(
            Document.kind == "help-page",
            Document.url.startswith(f"{parts.scheme}://{parts.netloc}/", autoescape=True),
        )
    ).one()
    return HelpCentreSource(sitemap_url=address, pages_found=pages, last_synced_at=synced)
