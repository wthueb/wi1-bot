from unittest.mock import MagicMock, patch

import pytest
import requests

from wi1_bot.common.config import PushoverConfig
from wi1_bot.common.push import PushDeliveryError, send


@pytest.fixture
def pushover() -> PushoverConfig:
    return PushoverConfig(api_key="api", user_key="user", devices="phone,tablet")


def test_checked_send_posts_credentials_devices_and_options(pushover: PushoverConfig) -> None:
    with patch("wi1_bot.common.push.requests.post") as post:
        post.return_value.status_code = 200
        post.return_value.json.return_value = {"status": 1}
        send(
            pushover,
            "reason",
            title="radarr",
            url="https://arr/activity/queue",
            require_success=True,
            timeout=10,
        )

    post.assert_called_once_with(
        "https://api.pushover.net/1/messages.json",
        data={
            "token": "api",
            "user": "user",
            "message": "reason",
            "priority": 0,
            "device": "phone,tablet",
            "title": "radarr",
            "url": "https://arr/activity/queue",
        },
        timeout=10,
    )


@pytest.mark.parametrize("status_code", [201, 400, 429, 500])
def test_checked_send_rejects_http_failures(pushover: PushoverConfig, status_code: int) -> None:
    with patch("wi1_bot.common.push.requests.post") as post:
        post.return_value.status_code = status_code
        with pytest.raises(PushDeliveryError):
            send(pushover, "reason", require_success=True)


@pytest.mark.parametrize("result", [{"status": 0}, {}, [], None, "invalid"])
def test_checked_send_rejects_unsuccessful_payload(
    pushover: PushoverConfig, result: object
) -> None:
    with patch("wi1_bot.common.push.requests.post") as post:
        post.return_value.status_code = 200
        post.return_value.json.return_value = result
        with pytest.raises(PushDeliveryError):
            send(pushover, "reason", require_success=True)


def test_checked_send_rejects_invalid_json(pushover: PushoverConfig) -> None:
    with patch("wi1_bot.common.push.requests.post") as post:
        post.return_value.status_code = 200
        post.return_value.json.side_effect = ValueError("invalid")
        with pytest.raises(PushDeliveryError):
            send(pushover, "reason", require_success=True)


def test_checked_send_propagates_timeout(pushover: PushoverConfig) -> None:
    with patch("wi1_bot.common.push.requests.post", side_effect=requests.Timeout):
        with pytest.raises(requests.Timeout):
            send(pushover, "reason", require_success=True, timeout=10)


def test_unconfigured_send_remains_noop_unless_checked() -> None:
    with patch("wi1_bot.common.push.requests.post") as post:
        assert send(None, "reason") is None
        with pytest.raises(PushDeliveryError):
            send(None, "reason", require_success=True)
    post.assert_not_called()


def test_default_send_does_not_check_response(pushover: PushoverConfig) -> None:
    response = MagicMock(status_code=400)
    with patch("wi1_bot.common.push.requests.post", return_value=response):
        assert send(pushover, "reason") is None
    response.json.assert_not_called()
