"""Tests for the single-instance lock and uninstall ordering guarantees."""

import os
from pathlib import Path
from unittest.mock import call, patch

from ollama_stats import launcher


class TestInstanceLock:
  def test_second_acquire_returns_none(self, tmp_path: Path) -> None:
    with patch.object(launcher, "instance_lock_path", return_value=tmp_path / "lock"):
      first = launcher.acquire_instance_lock()
      assert first is not None
      try:
        assert launcher.acquire_instance_lock() is None
      finally:
        os.close(first)

  def test_release_allows_reacquire(self, tmp_path: Path) -> None:
    with patch.object(launcher, "instance_lock_path", return_value=tmp_path / "lock"):
      fd = launcher.acquire_instance_lock()
      assert fd is not None
      os.close(fd)
      second = launcher.acquire_instance_lock()
      assert second is not None  # lock freed on release
      os.close(second)

  def test_creates_parent_directory(self, tmp_path: Path) -> None:
    lock_dir = tmp_path / "nested" / "dir"
    with patch.object(launcher, "instance_lock_path", return_value=lock_dir / "lock"):
      fd = launcher.acquire_instance_lock()
      assert fd is not None
      assert lock_dir.is_dir()
      os.close(fd)

  def test_lock_file_mode_is_owner_only(self, tmp_path: Path) -> None:
    lock_file = tmp_path / "lock"
    with patch.object(launcher, "instance_lock_path", return_value=lock_file):
      fd = launcher.acquire_instance_lock()
      assert fd is not None
      os.close(fd)
      assert os.stat(lock_file).st_mode & 0o777 == 0o600


class TestUninstallOrder:
  def test_removes_plist_before_bootout(self, tmp_path: Path) -> None:
    plist = tmp_path / "agent.plist"
    plist.write_text("<plist/>")
    with (
      patch.object(launcher, "plist_path", return_value=plist),
      patch.object(launcher, "_launchctl") as launchctl,
    ):
      launcher.uninstall()
    # unlink must not appear after the bootout call: bootout may kill us.
    assert launchctl.call_args_list == [
      call("bootout", f"{launcher.gui_domain()}/{launcher.LABEL}")
    ]
    assert not plist.exists()

  def test_missing_plist_still_bootouts(self, tmp_path: Path) -> None:
    with (
      patch.object(launcher, "plist_path", return_value=tmp_path / "absent.plist"),
      patch.object(launcher, "_launchctl") as launchctl,
    ):
      launcher.uninstall()
    assert launchctl.call_args_list == [
      call("bootout", f"{launcher.gui_domain()}/{launcher.LABEL}")
    ]

  def test_bootout_failure_does_not_restore_plist(self, tmp_path: Path) -> None:
    plist = tmp_path / "agent.plist"
    plist.write_text("<plist/>")
    with (
      patch.object(launcher, "plist_path", return_value=plist),
      patch.object(launcher, "_launchctl", side_effect=launcher.LauncherError("killed")),
    ):
      launcher.uninstall()  # must not raise, plist stays removed
    assert not plist.exists()


class TestInstallCleansStaleLoad:
  def test_bootout_failure_on_install_is_tolerated(self, tmp_path: Path) -> None:
    plist = tmp_path / "agent.plist"
    with (
      patch.object(launcher, "plist_path", return_value=plist),
      patch.object(launcher, "render_plist", return_value="<plist/>"),
      patch.object(launcher, "resolve_program", return_value=["/bin/echo"]),
      patch.object(
        launcher, "_launchctl", side_effect=[launcher.LauncherError("not loaded"), None]
      ) as launchctl,
      patch.object(launcher, "gui_domain", return_value="gui/501"),
    ):
      launcher.install()
    assert launchctl.call_args_list == [
      call("bootout", "gui/501/com.christophevg.ollama-stats"),
      call("bootstrap", "gui/501", str(plist)),
    ]
