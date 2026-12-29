"""Tests for the first-run wizard: scaffolding, gating, and key storage."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from ollama_stats import config


@pytest.fixture()
def tmp_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
  """Isolate Path.home() and CWD so tests never touch the real user config."""
  monkeypatch.setattr(config.Path, "home", staticmethod(lambda: tmp_path))
  monkeypatch.chdir(tmp_path)
  return tmp_path


class TestScaffold:
  def test_creates_file_with_active_keyring_ref(self, tmp_home: Path) -> None:
    path = config.scaffold_user_config(include_key_ref=True)
    content = (tmp_home / ".ollama-stats.toml").read_text()
    assert path == str(tmp_home / ".ollama-stats.toml")
    assert 'api_key = "${keyring:ollama-stats/api-key}"' in content
    assert "poll_seconds = 60" in content

  def test_skip_leaves_keyring_ref_commented(self, tmp_home: Path) -> None:
    config.scaffold_user_config(include_key_ref=False)
    content = (tmp_home / ".ollama-stats.toml").read_text()
    assert "# api_key" in content

  def test_never_overwrites_existing(self, tmp_home: Path) -> None:
    target = tmp_home / ".ollama-stats.toml"
    target.write_text("# mine\n")
    config.scaffold_user_config()
    assert target.read_text() == "# mine\n"

  def test_file_mode_is_owner_only(self, tmp_home: Path) -> None:
    config.scaffold_user_config()
    assert os.stat(tmp_home / ".ollama-stats.toml").st_mode & 0o777 == 0o600

  def test_user_config_exists_reflects_reality(self, tmp_home: Path) -> None:
    assert config.user_config_exists() is False
    config.scaffold_user_config()
    assert config.user_config_exists() is True


class TestSetupFirstRun:
  def test_non_interactive_returns_none(self, tmp_home: Path) -> None:
    with (
      patch.object(config.sys.stdin, "isatty", return_value=False),
      patch.object(config, "load_config", return_value=config.Config()),
    ):
      assert config.setup_first_run() is None

  def test_interactive_with_key_stores_and_scaffolds(self, tmp_home: Path) -> None:
    stored: dict[str, str] = {}
    with (
      patch.object(config.sys.stdin, "isatty", return_value=True),
      patch.object(config, "load_config", return_value=config.Config()),
      patch.object(config.getpass, "getpass", return_value="  secret-key \n"),
      patch.object(config, "store_api_key", side_effect=lambda k: stored.update(key=k)),
    ):
      result = config.setup_first_run()
    assert stored["key"] == "secret-key"  # stripped
    assert result is not None
    content = (tmp_home / ".ollama-stats.toml").read_text()
    assert "# api_key" not in content  # active keyring reference

  def test_interactive_without_key_scaffolds_commented(self, tmp_home: Path) -> None:
    with (
      patch.object(config.sys.stdin, "isatty", return_value=True),
      patch.object(config, "load_config", return_value=config.Config()),
      patch.object(config.getpass, "getpass", return_value=""),
      patch.object(config, "store_api_key", side_effect=AssertionError("must not store")),
    ):
      result = config.setup_first_run()
    assert result is not None
    assert "# api_key" in (tmp_home / ".ollama-stats.toml").read_text()

  def test_keyring_failure_degrades_gracefully(self, tmp_home: Path) -> None:
    with (
      patch.object(config.sys.stdin, "isatty", return_value=True),
      patch.object(config, "load_config", return_value=config.Config()),
      patch.object(config.getpass, "getpass", return_value="secret-key"),
      patch.object(config, "store_api_key", side_effect=RuntimeError("locked")),
    ):
      result = config.setup_first_run()  # must not raise
    assert result is not None
