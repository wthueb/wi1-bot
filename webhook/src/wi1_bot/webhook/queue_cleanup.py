from typing import Literal

import structlog

from wi1_bot.arr import ArrQueueItem, ArrQueueItemNotFound
from wi1_bot.arr.history import DownloadOrigin
from wi1_bot.webhook.autobrr import ArrTarget
from wi1_bot.webhook.metrics import QUEUE_CLEANUP_ITEMS

logger = structlog.get_logger(__name__)

OriginCheck = DownloadOrigin | Literal["error"]


class ArrQueueCleanup:
    def __init__(self, *, manually_added: bool = False) -> None:
        self._manually_added = manually_added

    def handle(
        self, target: ArrTarget, item: ArrQueueItem, origins: dict[str, OriginCheck]
    ) -> bool:
        """Return whether cleanup resolved the item, including not-found races."""
        if not item.is_import_downgrade:
            return False

        metrics = QUEUE_CLEANUP_ITEMS.labels
        if not self._manually_added:
            origin = self._check_origin(target, item.download_id, origins)
            if origin != "automatic":
                outcome = {
                    "manual": "skipped_manual",
                    "unknown": "skipped_unknown",
                    "error": "origin_error",
                }[origin]
                logger.debug("import downgrade cleanup skipped", origin=origin)
                metrics(target=target.name, protocol=item.protocol, outcome=outcome).inc()
                return False

        remove_from_client = item.protocol == "usenet"
        try:
            target.client.remove_queue_item(item.id, remove_from_client=remove_from_client)
        except ArrQueueItemNotFound:
            outcome = "already_resolved"
            logger.info("import downgrade was already resolved")
        except Exception as exc:
            outcome = "error"
            logger.warning(
                "import downgrade cleanup failed",
                title=item.title,
                error_type=type(exc).__name__,
                exc_info=True,
            )
        else:
            outcome = "removed" if remove_from_client else "ignored"
            logger.info("import downgrade cleanup completed", title=item.title, action=outcome)

        metrics(target=target.name, protocol=item.protocol, outcome=outcome).inc()
        return outcome != "error"

    def _check_origin(
        self,
        target: ArrTarget,
        download_id: str | None,
        origins: dict[str, OriginCheck],
    ) -> OriginCheck:
        if download_id is None or not download_id.strip():
            return "unknown"
        if download_id not in origins:
            try:
                origins[download_id] = target.client.get_download_origin(download_id)
            except Exception as exc:
                origins[download_id] = "error"
                logger.warning(
                    "arr download origin lookup failed",
                    error_type=type(exc).__name__,
                    exc_info=True,
                )
        return origins[download_id]


__all__ = ["ArrQueueCleanup"]
