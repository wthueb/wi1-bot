import requests

from wi1_bot.common.config import PushoverConfig


class PushDeliveryError(Exception):
    """Pushover did not confirm acceptance of the notification."""


def send(
    pushover: PushoverConfig | None,
    msg: str,
    title: str | None = None,
    url: str | None = None,
    priority: int = 0,
    *,
    require_success: bool = False,
    timeout: float | None = None,
) -> None:
    if pushover is None:
        if require_success:
            raise PushDeliveryError("Pushover is not configured")
        return

    data = {
        "token": pushover.api_key,
        "user": pushover.user_key,
        "message": msg,
        "priority": priority,
        "device": pushover.devices,
    }

    if title is not None:
        data["title"] = title

    if url is not None:
        data["url"] = url

    r = requests.post("https://api.pushover.net/1/messages.json", data=data, timeout=timeout)

    if require_success:
        if r.status_code != 200:
            raise PushDeliveryError("Pushover returned an unsuccessful HTTP status")
        try:
            result: object = r.json()
        except ValueError as exc:
            raise PushDeliveryError("Pushover returned invalid JSON") from exc
        if not isinstance(result, dict) or result.get("status") != 1:
            raise PushDeliveryError("Pushover did not accept the notification")
