import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from time import monotonic
from urllib.parse import urlsplit, urlunsplit

import structlog
from structlog.contextvars import bound_contextvars, clear_contextvars

from wi1_bot.arr import ArrQueueItem
from wi1_bot.common import PushoverConfig, push
from wi1_bot.webhook.autobrr import ArrTarget, TargetName
from wi1_bot.webhook.config import QueueConfig
from wi1_bot.webhook.metrics import (
    QUEUE_CLEANUP_POLLS,
    QUEUE_NOTIFICATIONS,
    QUEUE_POLLS,
)
from wi1_bot.webhook.queue_cleanup import ArrQueueCleanup, OriginCheck

logger = structlog.get_logger(__name__)


@dataclass
class _NotificationEpisode:
    pending_since: float | None = None
    notified: bool = False


def _truncate(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _notification_body(item: ArrQueueItem) -> str:
    reasons = [
        text
        for status in item.status_messages
        for text in (status.title, *status.messages)
        if text.strip()
    ]
    if item.is_import_pending:
        reasons.insert(0, "Import still pending; review this item in Arr.")
    elif not reasons:
        reasons = ["Automatic import is blocked; review this item in Arr."]
    return _truncate("\n".join([_truncate(item.title, 256), *reasons]), 1024)


def _queue_url(dashboard_url: str) -> str:
    parts = urlsplit(dashboard_url)
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path.rstrip("/") + "/activity/queue", "", "")
    )


class ArrQueueWorker:
    def __init__(
        self,
        targets: Iterable[ArrTarget],
        queue_config: QueueConfig,
        *,
        dashboard_urls: Mapping[TargetName, str] | None = None,
        pushover: PushoverConfig | None = None,
    ) -> None:
        self._targets = tuple(targets)
        self._poll_interval = queue_config.poll_interval
        self._cleanup = (
            ArrQueueCleanup(manually_added=queue_config.cleanup.manually_added)
            if queue_config.cleanup.enabled
            else None
        )
        notifications = queue_config.manual_interaction_notifications
        self._notifications_enabled = notifications.enabled
        self._import_pending_minutes = notifications.import_pending_minutes
        self._pushover = pushover
        urls = dashboard_urls or {}
        self._queue_urls = (
            {target.name: _queue_url(urls[target.name]) for target in self._targets}
            if self._notifications_enabled
            else {}
        )
        self._episodes: dict[TargetName, dict[int, _NotificationEpisode]] = {
            target.name: {} for target in self._targets
        }
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="arr-queue", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=30)

    def _run(self) -> None:
        while not self._stop.is_set():
            self.run_once()
            if self._stop.wait(self._poll_interval):
                break

    def run_once(self) -> None:
        clear_contextvars()
        for target in self._targets:
            if self._stop.is_set():
                break
            with bound_contextvars(target=target.name):
                self._scan_target(target)

    def _record_poll(self, target: ArrTarget, outcome: str) -> None:
        QUEUE_POLLS.labels(target=target.name, outcome=outcome).inc()
        if self._cleanup is not None:
            QUEUE_CLEANUP_POLLS.labels(target=target.name, outcome=outcome).inc()

    def _scan_target(self, target: ArrTarget) -> None:
        try:
            items = target.client.get_queue_items()
        except Exception as exc:
            self._record_poll(target, "error")
            logger.warning("arr queue poll failed", error_type=type(exc).__name__, exc_info=True)
            return

        observed_at = monotonic()
        self._record_poll(target, "success")
        logger.debug("arr queue poll completed", item_count=len(items))
        episodes = self._episodes[target.name]
        if episodes:
            for item_id in episodes.keys() - {item.id for item in items}:
                del episodes[item_id]
        origins: dict[str, OriginCheck] = {}
        for item in items:
            if self._stop.is_set():
                break
            with bound_contextvars(queue_item_id=item.id, protocol=item.protocol):
                handled = self._cleanup is not None and self._cleanup.handle(target, item, origins)
                if handled:
                    episodes.pop(item.id, None)
                elif self._notifications_enabled:
                    self._check_notification(target, item, episodes, observed_at)

    def _check_notification(
        self,
        target: ArrTarget,
        item: ArrQueueItem,
        episodes: dict[int, _NotificationEpisode],
        observed_at: float,
    ) -> None:
        pending = self._import_pending_minutes > 0 and item.is_import_pending
        if not pending and not item.requires_manual_interaction:
            episodes.pop(item.id, None)
            return

        episode = episodes.get(item.id)
        if episode is None:
            episode = episodes[item.id] = _NotificationEpisode()

        if pending:
            if episode.pending_since is None:
                episode.pending_since = observed_at
            if (observed_at - episode.pending_since) / 60 < self._import_pending_minutes:
                return
        else:
            episode.pending_since = None

        if not episode.notified:
            episode.notified = self._notify(target, item)

    def _notify(self, target: ArrTarget, item: ArrQueueItem) -> bool:
        try:
            push.send(
                self._pushover,
                _notification_body(item),
                title=f"{target.name}: manual interaction required",
                url=self._queue_urls[target.name],
                require_success=True,
                timeout=10,
            )
        except Exception as exc:
            QUEUE_NOTIFICATIONS.labels(target=target.name, outcome="error").inc()
            logger.warning("arr queue notification failed", error_type=type(exc).__name__)
            return False

        QUEUE_NOTIFICATIONS.labels(target=target.name, outcome="sent").inc()
        logger.info("arr queue notification sent")
        return True
