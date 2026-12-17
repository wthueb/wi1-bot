from unittest.mock import MagicMock, patch

import pytest
from pydantic import HttpUrl

import wi1_bot.webhook.scripts.serve as serve_mod
from wi1_bot.arr import ArrConfig
from wi1_bot.webhook.autobrr import ArrTarget
from wi1_bot.webhook.config import QueueConfig


@pytest.mark.parametrize("cleanup_enabled", [False, True])
@pytest.mark.parametrize("notifications_enabled", [False, True])
@pytest.mark.parametrize("manually_added", [False, True])
@pytest.mark.parametrize("serve_fails", [False, True])
def test_queue_worker_lifecycle_follows_configuration(
    cleanup_enabled: bool, notifications_enabled: bool, manually_added: bool, serve_fails: bool
) -> None:
    queue = QueueConfig.model_validate(
        {
            "poll_interval": 5,
            "cleanup": {"enabled": cleanup_enabled, "manually_added": manually_added},
            "manual_interaction_notifications": {
                "enabled": notifications_enabled,
                "import_pending_minutes": 20,
            },
        }
    )
    worker = MagicMock()

    with (
        patch.object(serve_mod.config.webhook, "queue", queue),
        patch.object(serve_mod, "setup_logging"),
        patch.object(serve_mod.structlog, "get_logger") as get_logger,
        patch.object(serve_mod, "get_db_path"),
        patch.object(serve_mod, "init_db"),
        patch.object(serve_mod, "ArrQueueWorker", return_value=worker) as worker_cls,
        patch.object(serve_mod, "serve", side_effect=RuntimeError if serve_fails else None),
    ):
        if serve_fails:
            with pytest.raises(RuntimeError):
                serve_mod.main()
        else:
            serve_mod.main()

    if cleanup_enabled or notifications_enabled:
        worker_cls.assert_called_once()
        args, kwargs = worker_cls.call_args
        assert args == (serve_mod.autobrr_targets, queue)
        assert kwargs["pushover"] is serve_mod.config.pushover
        for target in serve_mod.autobrr_targets:
            arr_config = getattr(serve_mod.config, target.name)
            assert kwargs["dashboard_urls"][target.name] == str(arr_config.url)
        worker.start.assert_called_once_with()
        worker.stop.assert_called_once_with()
        get_logger.return_value.info.assert_any_call(
            "arr queue worker started",
            poll_interval=5,
            cleanup_enabled=cleanup_enabled,
            manually_added=manually_added,
            notifications_enabled=notifications_enabled,
            import_pending_minutes=20,
        )
    else:
        worker_cls.assert_not_called()


@pytest.mark.parametrize("external_url", [None, "https://public.example/proxy/"])
def test_worker_receives_optional_4k_dashboard_urls(external_url: str | None) -> None:
    queue = QueueConfig.model_validate({"manual_interaction_notifications": {"enabled": True}})
    instances: dict[str, ArrConfig] = {
        name: getattr(serve_mod.config, kind).model_copy(
            update={
                "url": HttpUrl(f"http://{name}:8989/{name}/"),
                "external_url": HttpUrl(f"{external_url}{name}/") if external_url else None,
            }
        )
        for name, kind in [
            ("radarr", "radarr"),
            ("sonarr", "sonarr"),
            ("radarr4k", "radarr"),
            ("sonarr4k", "sonarr"),
        ]
    }
    targets = [
        *serve_mod.autobrr_targets,
        ArrTarget("radarr4k", "radarr", serve_mod.autobrr_targets[0].client),
        ArrTarget("sonarr4k", "sonarr", serve_mod.autobrr_targets[-1].client),
    ]
    with (
        patch.object(serve_mod.config.webhook, "queue", queue),
        patch.object(serve_mod.config, "radarr", instances["radarr"]),
        patch.object(serve_mod.config, "sonarr", instances["sonarr"]),
        patch.object(serve_mod.config, "radarr4k", instances["radarr4k"]),
        patch.object(serve_mod.config, "sonarr4k", instances["sonarr4k"]),
        patch.object(serve_mod, "autobrr_targets", targets),
        patch.object(serve_mod, "setup_logging"),
        patch.object(serve_mod, "get_db_path"),
        patch.object(serve_mod, "init_db"),
        patch.object(serve_mod, "ArrQueueWorker") as worker_cls,
        patch.object(serve_mod, "serve"),
    ):
        serve_mod.main()
    assert worker_cls.call_args.kwargs["dashboard_urls"] == {
        name: f"{external_url}{name}/" if external_url else f"http://{name}:8989/{name}/"
        for name in instances
    }
