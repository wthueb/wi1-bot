from unittest.mock import patch

import pytest
from pydantic import ValidationError

from wi1_bot.arr import ArrConfig, Radarr, Sonarr


def _config(**overrides: object) -> ArrConfig:
    return ArrConfig.model_validate(
        {
            "url": "http://arr:8989/internal/",
            "api_key": "test",
            "root_folder": "/media",
            "instance_name": "Arr",
            **overrides,
        }
    )


def test_external_url_is_optional() -> None:
    assert _config().external_url is None
    assert _config(external_url=None).external_url is None


@pytest.mark.parametrize("url", ["http://public.example/sonarr", "https://public.example/proxy/"])
def test_external_url_accepts_http_and_https(url: str) -> None:
    config = _config(external_url=url)

    assert str(config.external_url) == url
    assert str(config.url) == "http://arr:8989/internal/"


@pytest.mark.parametrize("url", ["", "not-a-url", "ftp://public.example/sonarr"])
def test_external_url_rejects_invalid_urls(url: str) -> None:
    with pytest.raises(ValidationError):
        _config(external_url=url)


@pytest.mark.parametrize(
    ("client_class", "patch_target"),
    [
        (Radarr, "wi1_bot.arr.radarr.RadarrClient"),
        (Sonarr, "wi1_bot.arr.sonarr.SonarrClient"),
    ],
)
def test_external_url_does_not_change_api_connection(
    client_class: type[Radarr] | type[Sonarr], patch_target: str
) -> None:
    config = _config(external_url="https://public.example/proxy/")

    with patch(patch_target) as client:
        client_class.from_config(config)

    client.assert_called_once_with(
        host="arr", api_key="test", port=8989, tls=False, base_path="/internal/"
    )
