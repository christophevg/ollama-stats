"""Tests for the self-update module: version compare, PyPI check, upgrade."""

from unittest.mock import MagicMock, patch

import httpx
import pytest

from ollama_stats import updates


class TestParseVersion:
  def test_parses_integer_parts(self) -> None:
    assert updates.parse_version("0.1.0") == (0, 1, 0)

  def test_single_and_wide(self) -> None:
    assert updates.parse_version("1") == (1,)
    assert updates.parse_version("1.22.333.4444") == (1, 22, 333, 4444)

  def test_rejects_prerelease_and_garbage(self) -> None:
    assert updates.parse_version("0.1.0rc1") is None
    assert updates.parse_version("0.1.0.dev5") is None
    assert updates.parse_version("") is None
    assert updates.parse_version("latest!") is None


class TestIsNewer:
  def test_strictly_greater(self) -> None:
    assert updates.is_newer("0.1.0", "0.1.1")
    assert updates.is_newer("0.9.9", "1.0")

  def test_equal_or_older_is_no(self) -> None:
    assert not updates.is_newer("0.1.0", "0.1.0")
    assert not updates.is_newer("0.1.1", "0.1.0")

  def test_different_widths_zero_padded(self) -> None:
    assert updates.is_newer("0.1", "0.1.1")
    assert not updates.is_newer("0.1.0", "0.1")  # equal once padded
    assert updates.is_newer("1.0", "1.0.1")
    assert not updates.is_newer("1.0", "0.9.9")  # 0.9.9 is older than 1.0.0

  def test_unparseable_stays_silent(self) -> None:
    assert not updates.is_newer("0.1.0", "0.1.0rc1")
    assert not updates.is_newer("dev", "1.0")


class TestLatestVersion:
  @staticmethod
  def _response(status_code: int, payload: dict) -> MagicMock:
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload
    return response

  def test_returns_pypi_version(self) -> None:
    with patch.object(
      updates.httpx, "get", return_value=self._response(200, {"info": {"version": "9.9.9"}})
    ):
      assert updates.latest_version() == "9.9.9"

  def test_http_error_returns_none(self) -> None:
    def boom(*args, **kwargs):
      raise httpx.ConnectError("down")

    with patch.object(updates.httpx, "get", side_effect=boom):
      assert updates.latest_version() is None

  def test_bad_schema_returns_none(self) -> None:
    with patch.object(updates.httpx, "get", return_value=self._response(200, {"nope": {}})):
      assert updates.latest_version() is None


class TestFindUv:
  def test_prefers_path(self) -> None:
    with patch.object(updates.shutil, "which", return_value="/usr/bin/uv"):
      assert updates.find_uv() == "/usr/bin/uv"

  def test_falls_back_to_common_locations(self) -> None:
    with (
      patch.object(updates.shutil, "which", return_value=None),
      patch.object(updates.Path, "is_file", return_value=True),
    ):
      assert updates.find_uv() == str(updates.Path.home() / ".local" / "bin" / "uv")

  def test_missing_everywhere_is_none(self) -> None:
    with (
      patch.object(updates.shutil, "which", return_value=None),
      patch.object(updates.Path, "is_file", return_value=False),
    ):
      assert updates.find_uv() is None


class TestUpgradeArgv:
  def test_uv_tool_upgrade_when_uv_found(self) -> None:
    with patch.object(updates, "find_uv", return_value="/opt/uv"):
      assert updates.upgrade_argv() == ["/opt/uv", "tool", "upgrade", "ollama-stats"]

  def test_pip_fallback_without_uv(self) -> None:
    with patch.object(updates, "find_uv", return_value=None):
      argv = updates.upgrade_argv()
      assert argv[0] == updates.sys.executable
      assert argv[-2:] == ["--upgrade", "ollama-stats"]


class TestRunUpgrade:
  def test_success(self) -> None:
    proc = subprocess_completed(returncode=0, stdout="Installed 1 package\n", stderr="")
    with patch.object(updates.subprocess, "run", return_value=proc):
      assert updates.run_upgrade() == (True, "Installed 1 package")

  def test_failure_reports_last_stderr_line(self) -> None:
    proc = subprocess_completed(returncode=1, stdout="", stderr="warn\nno such tool\n")
    with patch.object(updates.subprocess, "run", return_value=proc):
      ok, detail = updates.run_upgrade()
      assert not ok
      assert detail == "no such tool"

  def test_silent_failure_reports_exit_code(self) -> None:
    proc = subprocess_completed(returncode=2, stdout="", stderr="")
    with patch.object(updates.subprocess, "run", return_value=proc):
      ok, detail = updates.run_upgrade()
      assert not ok
      assert detail == "exit code 2"

  def test_missing_binary_reports_oserror(self) -> None:
    with patch.object(updates.subprocess, "run", side_effect=OSError("no exec")):
      ok, detail = updates.run_upgrade()
      assert not ok
      assert "no exec" in detail


def subprocess_completed(returncode: int, stdout: str, stderr: str):
  """A stand-in CompletedProcess (module import kept at the top)."""
  from subprocess import CompletedProcess

  return CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


@pytest.mark.parametrize(
  ("local", "remote", "expected"),
  [
    ("0.1.0", "0.1.0", False),
    ("0.1.0", "0.2.0", True),
    ("2.0.0", "10.0.0", True),
    ("10.0", "9.99.9", False),
  ],
)
def test_is_newer_table(local: str, remote: str, expected: bool) -> None:
  assert updates.is_newer(local, remote) is expected
