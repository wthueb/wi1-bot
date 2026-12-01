from collections.abc import Iterator
from typing import cast
from unittest.mock import MagicMock, patch

import pytest
from prometheus_client import REGISTRY
from structlog.contextvars import merge_contextvars
from structlog.testing import capture_logs

from wi1_bot.arr import ArrQueueItem, ArrQueueItemNotFound, Radarr, Sonarr
from wi1_bot.common.config import PushoverConfig
from wi1_bot.common.push import PushDeliveryError
from wi1_bot.webhook.autobrr import ArrTarget, TargetName
from wi1_bot.webhook.config import QueueConfig
from wi1_bot.webhook.queue_worker import ArrQueueWorker


@pytest.fixture
def send() -> Iterator[MagicMock]:
    with patch("wi1_bot.webhook.queue_worker.push.send") as mock:
        yield mock


def _target(name: TargetName = "radarr") -> tuple[ArrTarget, MagicMock]:
    client = MagicMock()
    client.get_download_origin.return_value = "automatic"
    return ArrTarget(
        name, "radarr" if name.startswith("radarr") else "sonarr", cast(Radarr | Sonarr, client)
    ), client


def _item(item_id: int = 7, *, downgrade: bool = False) -> ArrQueueItem:
    return ArrQueueItem.model_validate(
        {
            "id": item_id,
            "title": "Movie.2026",
            "protocol": "usenet",
            "status": "completed",
            "downloadId": "download-7",
            "trackedDownloadStatus": "warning",
            "trackedDownloadState": "importBlocked",
            "statusMessages": [
                {
                    "title": "Movie.mkv",
                    "messages": [
                        "Not an upgrade for existing movie file(s)"
                        if downgrade
                        else "Not enough free space"
                    ],
                }
            ],
        }
    )


def _worker(
    targets: list[ArrTarget],
    *,
    cleanup: bool = False,
    urls: dict[TargetName, str] | None = None,
) -> ArrQueueWorker:
    config = QueueConfig.model_validate(
        {"cleanup": {"enabled": cleanup}, "manual_interaction_notifications": {"enabled": True}}
    )
    return ArrQueueWorker(
        targets,
        config,
        dashboard_urls=urls or {target.name: "https://arr.example" for target in targets},
        pushover=PushoverConfig(api_key="api", user_key="user", devices="phone,tablet"),
    )


def _sample(name: str, labels: dict[str, str]) -> float:
    return REGISTRY.get_sample_value(name, labels) or 0


@pytest.mark.parametrize("target_name", ["radarr", "radarr4k", "sonarr", "sonarr4k"])
@pytest.mark.parametrize("base_path", ["", "/", "/arr", "/arr/"])
def test_notification_content_and_dashboard_link(
    target_name: TargetName, base_path: str, send: MagicMock
) -> None:
    target, client = _target(target_name)
    client.get_queue_items.return_value = [_item()]
    worker = _worker([target], urls={target_name: "https://arr.example" + base_path})

    worker.run_once()

    send.assert_called_once_with(
        PushoverConfig(api_key="api", user_key="user", devices="phone,tablet"),
        "Movie.2026\nMovie.mkv\nNot enough free space",
        title=f"{target_name}: manual interaction required",
        url="https://arr.example" + base_path.rstrip("/") + "/activity/queue",
        require_success=True,
        timeout=10,
    )
    client.get_download_origin.assert_not_called()
    client.remove_queue_item.assert_not_called()


@pytest.mark.parametrize("state", [None, "downloading", "importPending", "importing", "imported"])
@pytest.mark.parametrize("status", ["warning", "error", "ok"])
def test_nonblocked_items_do_not_notify(state: str | None, status: str, send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.return_value = [
        _item().model_copy(
            update={
                "tracked_download_state": state,
                "tracked_download_status": status,
            }
        )
    ]
    _worker([target]).run_once()
    send.assert_not_called()


@pytest.mark.parametrize("result", [None, ArrQueueItemNotFound("gone")])
@pytest.mark.parametrize("protocol", ["usenet", "torrent"])
def test_cleanup_precedes_and_suppresses_notifications(
    result: Exception | None, protocol: str, send: MagicMock
) -> None:
    target, client = _target()
    client.get_queue_items.return_value = [
        _item(downgrade=True).model_copy(update={"protocol": protocol})
    ]
    client.remove_queue_item.side_effect = result
    worker = _worker([target], cleanup=True)

    worker.run_once()

    client.get_queue_items.assert_called_once_with()
    client.remove_queue_item.assert_called_once_with(7, remove_from_client=protocol == "usenet")
    send.assert_not_called()


@pytest.mark.parametrize("failure", ["manual", "unknown", "origin_error", "remove_error"])
def test_unhandled_downgrades_notify(failure: str, send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.return_value = [_item(downgrade=True)]
    if failure == "origin_error":
        client.get_download_origin.side_effect = RuntimeError("unavailable")
    elif failure == "remove_error":
        client.remove_queue_item.side_effect = RuntimeError("unavailable")
    else:
        client.get_download_origin.return_value = failure

    _worker([target], cleanup=True).run_once()

    send.assert_called_once()
    client.get_queue_items.assert_called_once_with()


def test_both_features_share_snapshot_and_preserve_cleanup_metrics(send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.return_value = [_item(downgrade=True), _item(8)]
    labels = {"target": "radarr", "outcome": "success"}
    before = _sample("wi1_bot_webhook_queue_cleanup_polls_total", labels)
    _worker([target], cleanup=True).run_once()
    client.get_queue_items.assert_called_once_with()
    client.remove_queue_item.assert_called_once()
    send.assert_called_once()
    assert _sample("wi1_bot_webhook_queue_cleanup_polls_total", labels) == before + 1


def test_notification_only_does_not_increment_cleanup_polls(send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.return_value = [_item()]
    labels = {"target": "radarr", "outcome": "success"}
    before = _sample("wi1_bot_webhook_queue_cleanup_polls_total", labels)
    _worker([target]).run_once()
    assert _sample("wi1_bot_webhook_queue_cleanup_polls_total", labels) == before
    send.assert_called_once()


def test_repeated_scans_and_reason_changes_are_deduplicated(send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.side_effect = [[_item()], [_item()], [_item(downgrade=True)]]
    worker = _worker([target])
    for _ in range(3):
        worker.run_once()
    send.assert_called_once()
    assert client.get_queue_items.call_count == 3


@pytest.mark.parametrize(
    "recovered", [[], [_item().model_copy(update={"tracked_download_state": "importPending"})]]
)
def test_recovery_or_disappearance_allows_new_notification(
    recovered: list[ArrQueueItem], send: MagicMock
) -> None:
    target, client = _target()
    client.get_queue_items.side_effect = [[_item()], recovered, [_item()]]
    worker = _worker([target])
    for _ in range(3):
        worker.run_once()
    assert send.call_count == 2


def test_failed_poll_preserves_deduplication(send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.side_effect = [[_item()], RuntimeError("unavailable"), [_item()]]
    worker = _worker([target])
    for _ in range(3):
        worker.run_once()
    send.assert_called_once()


def test_restart_forgets_deduplication(send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.return_value = [_item()]
    _worker([target]).run_once()
    _worker([target]).run_once()
    assert send.call_count == 2


def test_ids_are_scoped_to_instance(send: MagicMock) -> None:
    radarr, radarr_client = _target()
    sonarr, sonarr_client = _target("sonarr")
    for client in [radarr_client, sonarr_client]:
        client.get_queue_items.return_value = [_item()]
    worker = _worker([radarr, sonarr])
    worker.run_once()
    worker.run_once()
    assert send.call_count == 2
    assert [call.kwargs["title"] for call in send.call_args_list] == [
        "radarr: manual interaction required",
        "sonarr: manual interaction required",
    ]


def test_delivery_errors_retry_and_do_not_block_other_items_or_targets(send: MagicMock) -> None:
    first, first_client = _target()
    second, second_client = _target("sonarr")
    first_client.get_queue_items.return_value = [_item(), _item(8)]
    second_client.get_queue_items.return_value = [_item()]
    send.side_effect = [PushDeliveryError("rejected"), None, None, None]
    worker = _worker([first, second])
    worker.run_once()
    assert len(send.call_args_list) == 3
    worker.run_once()
    assert len(send.call_args_list) == 4
    worker.run_once()
    assert len(send.call_args_list) == 4


def test_failed_send_stops_retrying_after_recovery(send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.side_effect = [[_item()], []]
    send.side_effect = PushDeliveryError("rejected")
    worker = _worker([target])
    worker.run_once()
    worker.run_once()
    send.assert_called_once()


def test_notification_metrics_and_logs_use_bounded_context(send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.return_value = [_item()]
    sent_labels = {"target": "radarr", "outcome": "sent"}
    error_labels = {"target": "radarr", "outcome": "error"}
    sent_before = _sample("wi1_bot_webhook_queue_notifications_total", sent_labels)
    error_before = _sample("wi1_bot_webhook_queue_notifications_total", error_labels)
    send.side_effect = [PushDeliveryError("sensitive response"), None]
    worker = _worker([target])
    with capture_logs(processors=[merge_contextvars]) as logs:
        worker.run_once()
        worker.run_once()
        worker.run_once()
    assert _sample("wi1_bot_webhook_queue_notifications_total", sent_labels) == sent_before + 1
    assert _sample("wi1_bot_webhook_queue_notifications_total", error_labels) == error_before + 1
    events = [entry for entry in logs if entry["event"].startswith("arr queue notification")]
    assert [entry["event"] for entry in events] == [
        "arr queue notification failed",
        "arr queue notification sent",
    ]
    assert all(entry["target"] == "radarr" and entry["queue_item_id"] == 7 for entry in events)
    assert "sensitive response" not in str(logs)
    assert all("pushover" not in entry and "api_key" not in entry for entry in logs)


def test_target_poll_failure_does_not_block_other_targets(send: MagicMock) -> None:
    failed, failed_client = _target()
    healthy, healthy_client = _target("sonarr")
    failed_client.get_queue_items.side_effect = RuntimeError("unavailable")
    healthy_client.get_queue_items.return_value = [_item()]
    _worker([failed, healthy]).run_once()
    send.assert_called_once()
    assert send.call_args.kwargs["title"] == "sonarr: manual interaction required"


def test_notification_reasons_preserve_order_and_title_only_messages(send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.return_value = [
        ArrQueueItem.model_validate(
            {
                **_item().model_dump(),
                "status_messages": [
                    {"title": "Episode one", "messages": ["Reason one", "Reason two"]},
                    {"title": "Missing episodes", "messages": []},
                    {"title": "", "messages": ["Reason three"]},
                ],
            }
        )
    ]
    _worker([target]).run_once()
    assert send.call_args.args[1] == (
        "Movie.2026\nEpisode one\nReason one\nReason two\nMissing episodes\nReason three"
    )


@pytest.mark.parametrize("messages", [[], [{"title": " ", "messages": [""]}]])
def test_empty_reasons_use_fallback(messages: list[dict[str, object]], send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.return_value = [
        ArrQueueItem.model_validate(
            {
                **_item().model_dump(),
                "status_messages": messages,
            }
        )
    ]
    _worker([target]).run_once()
    assert (
        send.call_args.args[1]
        == "Movie.2026\nAutomatic import is blocked; review this item in Arr."
    )


def test_long_messages_leave_room_for_reasons_and_are_truncated(send: MagicMock) -> None:
    target, client = _target()
    client.get_queue_items.return_value = [
        ArrQueueItem.model_validate(
            {
                **_item().model_dump(),
                "title": "x" * 1500,
                "status_messages": [{"title": "File", "messages": ["Reason " + "é" * 1500]}],
            }
        )
    ]
    _worker([target]).run_once()
    body = send.call_args.args[1]
    assert len(body) == 1024
    assert len(body.splitlines()[0]) == 256
    assert "Reason " in body
    assert body.endswith("…")
