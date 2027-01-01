"""Command-line interface for ollama-stats.

``ollama-stats``            — run the menubar app (default)
``ollama-stats start``      — same, explicit
``ollama-stats install-startup``    — install + bootstrap the LaunchAgent
``ollama-stats uninstall-startup``  — remove the LaunchAgent
``ollama-stats startup-status``     — report LaunchAgent state
"""

from __future__ import annotations

import argparse
import sys

COMMANDS = ("start", "run", "install-startup", "uninstall-startup", "startup-status")


def build_parser() -> argparse.ArgumentParser:
  """Build the argument parser."""
  parser = argparse.ArgumentParser(
    prog="ollama-stats",
    description="Ollama usage stats in the macOS menu bar.",
  )
  parser.add_argument(
    "command",
    nargs="?",
    default="start",
    choices=COMMANDS,
    help="start|run (default) | install-startup | uninstall-startup | startup-status",
  )
  parser.add_argument(
    "--fake",
    action="store_true",
    help="render with a fixed fake dataset; no network, no API key",
  )
  return parser


def run_cli(argv: list[str] | None = None) -> int:
  """Execute the CLI; returns a process exit code."""
  args = build_parser().parse_args(argv)

  if args.command in ("start", "run"):
    # rumps/AppKit imports stay out of the management commands' import path.
    from .app import OllamaStatsApp
    from .config import get_api_key, load_config, setup_first_run, user_config_exists

    cfg = load_config()
    if get_api_key(cfg) is None and not user_config_exists():
      # First run, interactive terminal: offer a key + scaffold the config.
      # (No TTY — e.g. the LaunchAgent at login — skips silently to the
      # in-app "Set the API key…" menu item instead.)
      if (fresh := setup_first_run()) is not None:
        cfg = fresh
    app = OllamaStatsApp(
      poll_seconds=cfg.ollama.poll_seconds,
      notify_below_usd=cfg.ollama.notify_below_usd,
      fake=args.fake,
    )
    app.run()
    return 0

  # Management commands: macOS-only (launchctl), but import-safe anywhere.
  from . import launcher

  if args.command == "install-startup":
    target = launcher.install()
    print(f"Installed LaunchAgent: {target}")
    return 0
  if args.command == "uninstall-startup":
    launcher.uninstall()
    print("Uninstalled LaunchAgent.")
    return 0
  state = launcher.status()
  print(f"installed={state['installed']} loaded={state['loaded']} plist={state['plist']}")
  return 0


def main() -> None:
  """Console-script entry point."""
  sys.exit(run_cli())
