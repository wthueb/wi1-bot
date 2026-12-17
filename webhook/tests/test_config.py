from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from wi1_bot.webhook.config import Config, IMDbPopularListConfig, QueueConfig, WebhookConfig


@pytest.mark.parametrize("instance", ["radarr", "sonarr", "radarr4k", "sonarr4k"])
def test_arr_external_url_yaml_and_environment_precedence(
    instance: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.yaml"
    base = yaml.safe_load((Path(__file__).parents[2] / "tests" / "config.yaml").read_text())
    base[instance] = {
        **base["sonarr"],
        "url": "http://sonarr:8989/sonarr",
        "external_url": "https://public.example/sonarr",
    }
    config_path.write_text(yaml.safe_dump(base))
    monkeypatch.setenv("WB_CONFIG_PATH", str(config_path))

    settings = getattr(Config(), instance)
    assert str(settings.external_url) == "https://public.example/sonarr"
    assert str(settings.url) == "http://sonarr:8989/sonarr"

    monkeypatch.setenv(f"WB_{instance.upper()}__EXTERNAL_URL", "https://override.example/arr")
    settings = getattr(Config(), instance)
    assert str(settings.external_url) == "https://override.example/arr"
    assert str(settings.url) == "http://sonarr:8989/sonarr"


def test_queue_features_are_opt_in_with_sixty_second_default() -> None:
    queue = WebhookConfig().queue

    assert queue.cleanup.enabled is False
    assert queue.cleanup.manually_added is False
    assert queue.manual_interaction_notifications.enabled is False
    assert queue.manual_interaction_notifications.import_pending_minutes == 15
    assert queue.poll_interval == 60


@pytest.mark.parametrize("manually_added", [False, True])
def test_queue_cleanup_accepts_enabled_custom_interval(manually_added: bool) -> None:
    queue = QueueConfig.model_validate(
        {"poll_interval": 5, "cleanup": {"enabled": True, "manually_added": manually_added}}
    )

    assert queue.cleanup.enabled is True
    assert queue.cleanup.manually_added is manually_added
    assert queue.poll_interval == 5


@pytest.mark.parametrize("manually_added", [False, True])
def test_queue_cleanup_supports_nested_environment_overrides(
    monkeypatch: pytest.MonkeyPatch,
    manually_added: bool,
) -> None:
    monkeypatch.setenv("WB_WEBHOOK__QUEUE__CLEANUP__ENABLED", "true")
    monkeypatch.setenv("WB_WEBHOOK__QUEUE__POLL_INTERVAL", "12.5")
    monkeypatch.setenv("WB_WEBHOOK__QUEUE__CLEANUP__MANUALLY_ADDED", str(manually_added).lower())
    monkeypatch.setenv("WB_WEBHOOK__QUEUE__MANUAL_INTERACTION_NOTIFICATIONS__ENABLED", "true")
    monkeypatch.setenv("WB_PUSHOVER", '{"user_key":"user","api_key":"api","devices":"phone"}')

    queue = Config().webhook.queue

    assert queue.cleanup.enabled is True
    assert queue.cleanup.manually_added is manually_added
    assert queue.manual_interaction_notifications.enabled is True
    assert queue.poll_interval == 12.5


@pytest.mark.parametrize("manually_added", [False, True])
def test_queue_cleanup_loads_yaml_with_environment_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, manually_added: bool
) -> None:
    config_path = tmp_path / "config.yaml"
    base_config = (Path(__file__).parents[2] / "tests" / "config.yaml").read_text()
    config_path.write_text(
        base_config
        + "\nwebhook:\n"
        + "  queue:\n"
        + "    cleanup:\n"
        + f"      manually_added: {str(manually_added).lower()}\n"
    )
    monkeypatch.setenv("WB_CONFIG_PATH", str(config_path))
    monkeypatch.delenv("WB_WEBHOOK__QUEUE__CLEANUP__MANUALLY_ADDED", raising=False)

    assert Config().webhook.queue.cleanup.manually_added is manually_added

    monkeypatch.setenv(
        "WB_WEBHOOK__QUEUE__CLEANUP__MANUALLY_ADDED", str(not manually_added).lower()
    )
    assert Config().webhook.queue.cleanup.manually_added is not manually_added


@pytest.mark.parametrize("poll_interval", [0, -1])
def test_queue_cleanup_rejects_non_positive_interval(poll_interval: float) -> None:
    with pytest.raises(ValidationError):
        QueueConfig(poll_interval=poll_interval)


@pytest.mark.parametrize("field", ["queue_cleanup", "unknown_option"])
@pytest.mark.parametrize("value", [{}, {"enabled": False}, {"enabled": True}])
def test_unknown_webhook_yaml_fields_are_rejected(
    field: str, value: dict[str, bool], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.yaml"
    base = (Path(__file__).parents[2] / "tests" / "config.yaml").read_text()
    config_path.write_text(base + "\n" + yaml.safe_dump({"webhook": {field: value}}))
    monkeypatch.setenv("WB_CONFIG_PATH", str(config_path))
    with pytest.raises(ValidationError) as exc:
        Config()
    error = exc.value.errors()[0]
    assert error["loc"] == ("webhook", field)
    assert error["type"] == "extra_forbidden"
    assert error["msg"] == "Extra inputs are not permitted"


@pytest.mark.parametrize(
    ("key", "value", "field"),
    [
        ("WB_WEBHOOK__QUEUE_CLEANUP", "{}", "queue_cleanup"),
        ("WB_WEBHOOK__QUEUE_CLEANUP__ENABLED", "false", "queue_cleanup"),
        ("wb_webhook__queue_cleanup__poll_interval", "60", "queue_cleanup"),
        ("WB_WEBHOOK__UNKNOWN_OPTION", "false", "unknown_option"),
    ],
)
def test_unknown_webhook_environment_fields_are_rejected(
    key: str, value: str, field: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(key, value)
    with pytest.raises(ValidationError) as exc:
        Config()
    error = exc.value.errors()[0]
    assert error["loc"] == ("webhook", field)
    assert error["type"] == "extra_forbidden"
    assert error["msg"] == "Extra inputs are not permitted"


def test_notification_yaml_and_environment_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.yaml"
    base = (Path(__file__).parents[2] / "tests" / "config.yaml").read_text()
    config_path.write_text(
        base
        + yaml.safe_dump(
            {
                "pushover": {"api_key": "api", "user_key": "user", "devices": "phone,tablet"},
                "webhook": {
                    "queue": {
                        "poll_interval": 12.5,
                        "cleanup": {"enabled": False},
                        "manual_interaction_notifications": {
                            "enabled": True,
                            "import_pending_minutes": 20,
                        },
                    }
                },
            }
        )
    )
    monkeypatch.setenv("WB_CONFIG_PATH", str(config_path))
    settings = Config()
    assert settings.webhook.queue.manual_interaction_notifications.enabled is True
    assert settings.webhook.queue.manual_interaction_notifications.import_pending_minutes == 20
    assert settings.webhook.queue.cleanup.enabled is False
    assert settings.webhook.queue.poll_interval == 12.5
    assert settings.pushover is not None
    assert settings.pushover.devices == "phone,tablet"

    monkeypatch.setenv("WB_WEBHOOK__QUEUE__MANUAL_INTERACTION_NOTIFICATIONS__ENABLED", "false")
    monkeypatch.setenv(
        "WB_WEBHOOK__QUEUE__MANUAL_INTERACTION_NOTIFICATIONS__IMPORT_PENDING_MINUTES", "0"
    )
    monkeypatch.setenv("WB_WEBHOOK__QUEUE__POLL_INTERVAL", "30")
    settings = Config()
    assert settings.webhook.queue.manual_interaction_notifications.enabled is False
    assert settings.webhook.queue.manual_interaction_notifications.import_pending_minutes == 0
    assert settings.webhook.queue.poll_interval == 30


@pytest.mark.parametrize("minutes", [-1, 1.5, "invalid", None])
def test_invalid_pending_notification_delay_is_rejected(minutes: object) -> None:
    with pytest.raises(ValidationError, match="import_pending_minutes"):
        QueueConfig.model_validate(
            {"manual_interaction_notifications": {"import_pending_minutes": minutes}}
        )


def test_notifications_require_pushover(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WB_WEBHOOK__QUEUE__MANUAL_INTERACTION_NOTIFICATIONS__ENABLED", "true")
    monkeypatch.setenv("WB_PUSHOVER", "null")
    with pytest.raises(ValidationError, match="pushover configuration is required"):
        Config()


def test_imdb_popular_list_defaults_to_all_languages() -> None:
    filters = WebhookConfig().imdb_popular_list

    assert filters.include_languages == []
    assert filters.exclude_languages == []


def test_imdb_popular_list_normalizes_and_deduplicates_codes() -> None:
    filters = IMDbPopularListConfig(include_languages=[" EN ", "en", "JA"])

    assert filters.include_languages == ["en", "ja"]


@pytest.mark.parametrize("language", ["", "english", "e", "en-US", "1e", "éè"])
def test_imdb_popular_list_rejects_invalid_codes(language: str) -> None:
    with pytest.raises(ValidationError):
        IMDbPopularListConfig(include_languages=[language])


def test_imdb_popular_list_rejects_overlapping_codes() -> None:
    with pytest.raises(ValidationError, match="must not overlap"):
        IMDbPopularListConfig(include_languages=["EN"], exclude_languages=[" en "])


def test_imdb_popular_list_loads_yaml_and_nested_environment_overrides(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "radarr:\n"
        "  url: http://localhost:7878\n"
        "  api_key: test\n"
        "  root_folder: /movies\n"
        "  instance_name: Radarr\n"
        "sonarr:\n"
        "  url: http://localhost:8989\n"
        "  api_key: test\n"
        "  root_folder: /shows\n"
        "  instance_name: Sonarr\n"
        "webhook:\n"
        "  imdb_popular_list:\n"
        "    include_languages: [en, ja]\n"
        "    exclude_languages: [fr]\n"
    )
    monkeypatch.setenv("WB_CONFIG_PATH", str(config_path))
    assert Config().webhook.imdb_popular_list.include_languages == ["en", "ja"]

    monkeypatch.setenv("WB_WEBHOOK__IMDB_POPULAR_LIST__INCLUDE_LANGUAGES", '["DE"]')
    filters = Config().webhook.imdb_popular_list
    assert filters.include_languages == ["de"]
    assert filters.exclude_languages == ["fr"]
