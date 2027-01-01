"""Tests for ollama_stats.launcher: pure plist rendering and path logic."""

from pathlib import Path
from unittest.mock import call, patch

import ollama_stats.launcher as launcher
from ollama_stats.launcher import LABEL, plist_path, render_plist


class TestRenderPlist:
  def test_contains_label_and_run_at_load(self) -> None:
    xml = render_plist(["/usr/local/bin/ollama-stats", "run"], Path("/tmp/x.log"))
    assert f"<string>{LABEL}</string>" in xml
    assert "<key>RunAtLoad</key>" in xml
    assert "<true/>" in xml

  def test_program_arguments_are_rendered(self) -> None:
    xml = render_plist(["/bin/echo", "hello"], Path("/tmp/x.log"))
    assert "<key>ProgramArguments</key>" in xml
    assert "<string>/bin/echo</string>" in xml
    assert "<string>hello</string>" in xml

  def test_log_paths_are_escaped_into_both_streams(self) -> None:
    log = "/Users/x/Library/Logs/ollama-stats.log"
    xml = render_plist(["/bin/echo"], Path(log))
    assert xml.count(f"<string>{log}</string>") == 2
    assert "<key>StandardOutPath</key>" in xml
    assert "<key>StandardErrorPath</key>" in xml


class TestPaths:
  def test_plist_path_uses_homedir_launchagents(self) -> None:
    assert plist_path() == Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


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
