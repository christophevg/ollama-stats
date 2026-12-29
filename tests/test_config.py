"""Tests for ollama_stats.config: key resolution and graceful degradation."""

from unittest.mock import patch

import pytest

from ollama_stats import config
from ollama_stats.config import Config, OllamaConfig


class TestGetApiKeyOrder:
  """Config file value → keyring → environment (first hit wins)."""

  def test_config_value_wins_over_keyring_and_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = Config(ollama=OllamaConfig(api_key="from-config"))
    monkeypatch.setenv(config.ENV_VAR_NAME, "from-env")
    with patch.object(config, "_keyring_lookup", return_value="from-keyring"):
      assert config.get_api_key(cfg) == "from-config"

  def test_keyring_used_when_config_empty(self, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = Config(ollama=OllamaConfig(api_key=None))
    monkeypatch.setenv(config.ENV_VAR_NAME, "from-env")
    with patch.object(config, "_keyring_lookup", return_value="from-keyring"):
      assert config.get_api_key(cfg) == "from-keyring"

  def test_env_used_when_config_and_keyring_empty(self, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = Config(ollama=OllamaConfig(api_key=None))
    monkeypatch.setenv(config.ENV_VAR_NAME, "  from-env  ")
    with patch.object(config, "_keyring_lookup", return_value=None):
      assert config.get_api_key(cfg) == "from-env"

  def test_empty_env_string_treated_as_missing(self, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = Config(ollama=OllamaConfig(api_key=None))
    monkeypatch.setenv(config.ENV_VAR_NAME, "   ")
    with patch.object(config, "_keyring_lookup", return_value=None):
      assert config.get_api_key(cfg) is None


class TestLoadConfigDegradation:
  """Clevis failures degrade to defaults instead of crashing the menubar."""

  def test_load_failure_returns_default_config(self) -> None:
    with patch.object(config, "get_config", side_effect=RuntimeError("boom")):
      cfg = config.load_config()
    assert cfg == Config(ollama=OllamaConfig())

  def test_load_defaults_are_sane(self) -> None:
    assert config.load_config().ollama.poll_seconds == 60


class TestKeyringStore:
  """store_api_key writes under the documented service/username pair."""

  def test_store_uses_documented_service_and_username(self) -> None:
    recorded: dict[str, str] = {}

    class FakeKeyring:
      @staticmethod
      def set_password(service: str, username: str, password: str) -> None:
        recorded["service"] = service
        recorded["username"] = username
        recorded["password"] = password

    import types

    fake = types.ModuleType("keyring")
    fake.FakeKeyring = FakeKeyring  # type: ignore[attr-defined]
    fake.set_password = FakeKeyring.set_password  # type: ignore[attr-defined]
    with patch.dict("sys.modules", {"keyring": fake}):
      config.store_api_key("secret-key")
    assert recorded == {
      "service": "ollama-stats",
      "username": "api-key",
      "password": "secret-key",
    }
