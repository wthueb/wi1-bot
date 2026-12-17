import structlog
from waitress import serve

from wi1_bot.common import setup_logging
from wi1_bot.webhook import __version__
from wi1_bot.webhook.app import app, autobrr_targets
from wi1_bot.webhook.autobrr import TargetName
from wi1_bot.webhook.config import config
from wi1_bot.webhook.db import get_db_path, init_db
from wi1_bot.webhook.queue_worker import ArrQueueWorker


def main() -> None:
    setup_logging(config.general.log_format, name="wi1-bot-webhook")

    logger = structlog.get_logger(__name__)

    logger.info("starting wi1-bot-webhook", version=__version__)

    db_path = get_db_path()
    logger.info("running database migrations", database_path=str(db_path))
    init_db()
    logger.info("database initialized and migrations complete")

    queue_worker: ArrQueueWorker | None = None
    queue_config = config.webhook.queue
    notifications = queue_config.manual_interaction_notifications
    if queue_config.cleanup.enabled or notifications.enabled:
        dashboard_urls: dict[TargetName, str] = {
            "radarr": str(config.radarr.external_url or config.radarr.url),
            "sonarr": str(config.sonarr.external_url or config.sonarr.url),
        }
        if config.radarr4k is not None:
            dashboard_urls["radarr4k"] = str(config.radarr4k.external_url or config.radarr4k.url)
        if config.sonarr4k is not None:
            dashboard_urls["sonarr4k"] = str(config.sonarr4k.external_url or config.sonarr4k.url)
        queue_worker = ArrQueueWorker(
            autobrr_targets,
            queue_config,
            dashboard_urls=dashboard_urls,
            pushover=config.pushover,
        )
        queue_worker.start()
        logger.info(
            "arr queue worker started",
            poll_interval=queue_config.poll_interval,
            cleanup_enabled=queue_config.cleanup.enabled,
            manually_added=queue_config.cleanup.manually_added,
            notifications_enabled=notifications.enabled,
            import_pending_minutes=notifications.import_pending_minutes,
        )

    try:
        logger.info("starting webhook and job API", port=config.webhook.port)
        serve(app, host="0.0.0.0", port=config.webhook.port)
    finally:
        if queue_worker is not None:
            queue_worker.stop()


if __name__ == "__main__":
    main()
