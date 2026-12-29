"""Tests for ollama_stats.launcher: pure plist rendering and path logic."""

from pathlib import Path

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
