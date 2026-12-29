"""Tests for the CLI argument parser (entry-point import path for the wheel)."""

import pytest

from ollama_stats.cli import COMMANDS, build_parser


class TestParser:
  def test_default_command_is_start(self) -> None:
    assert build_parser().parse_args([]).command == "start"

  def test_run_alias_matches_start_path(self) -> None:
    assert build_parser().parse_args(["run"]).command == "run"

  def test_management_commands_parse(self) -> None:
    parser = build_parser()
    for command in ("install-startup", "uninstall-startup", "startup-status"):
      assert parser.parse_args([command]).command == command

  def test_unknown_command_rejected(self) -> None:
    with pytest.raises(SystemExit):
      build_parser().parse_args(["bogus"])

  def test_commands_tuple_matches_choices(self) -> None:
    assert set(COMMANDS) == {
      "start",
      "run",
      "install-startup",
      "uninstall-startup",
      "startup-status",
    }
