"""Self-update checks against PyPI.

Platform-neutral (httpx + subprocess only — no AppKit/rumps, CI runs this
on ubuntu): the menubar app polls the PyPI JSON API occasionally, compares
against the running version, and hands the actual upgrade to
``uv tool upgrade`` (or, as a fallback, ``pip install --upgrade``).

Version comparison is deliberately minimal: dot-separated integer parts
("0.1.0" → (0, 1, 0)), zero-padded to equal length. Anything else
(pre-releases, post/dev tags) fails to parse and makes the check silent —
an unparseable PyPI version never triggers nagging.

The upgrade runner prefers ``uv``: it is looked up via PATH first, then a
few common install locations — the LaunchAgent runs with a minimal PATH
where ``shutil.which`` alone would miss a Homebrew/uv-managed binary. With
no uv at all, the running interpreter's pip module does the upgrade.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import httpx

PACKAGE = "ollama-stats"
PYPI_JSON_URL = f"https://pypi.org/pypi/{PACKAGE}/json"
UV_FALLBACK_PATHS = ("~/.local/bin/uv", "/opt/homebrew/bin/uv", "/usr/local/bin/uv")


def parse_version(version: str) -> tuple[int, ...] | None:
  """Parse a dot-separated integer version; ``None`` for anything fancier."""
  parts: list[int] = []
  for bit in version.split("."):
    if not bit.isdigit():
      return None
    parts.append(int(bit))
  return tuple(parts)


def is_newer(local: str, remote: str) -> bool:
  """True when ``remote`` parses strictly greater than ``local``.

  Unparseable on either side (pre-releases, dev tags) means "no update" —
  the comparison stays silent, per this module's no-nagging rule.
  """
  local_parts, remote_parts = parse_version(local), parse_version(remote)
  if local_parts is None or remote_parts is None:
    return False
  width = max(len(local_parts), len(remote_parts))
  local_padded = local_parts + (0,) * (width - len(local_parts))
  remote_padded = remote_parts + (0,) * (width - len(remote_parts))
  return remote_padded > local_padded


def latest_version() -> str | None:
  """Fetch the newest release version string from PyPI's JSON API.

  Any failure (network down, odd schema, unexpected body) degrades to
  ``None`` — an update check must never break or delay the menubar.
  """
  try:
    response = httpx.get(PYPI_JSON_URL, timeout=10)
    response.raise_for_status()
    return str(response.json()["info"]["version"])
  except Exception:  # noqa: BLE001 - any failure means "no update"
    return None


def find_uv() -> str | None:
  """Locate a uv binary: PATH first, then common install locations."""
  uv = shutil.which("uv")
  if uv:
    return uv
  for candidate in UV_FALLBACK_PATHS:
    resolved = Path(os.path.expanduser(candidate))
    if resolved.is_file():
      return str(resolved)
  return None


def upgrade_argv() -> list[str]:
  """The argv that performs the upgrade for this installation kind.

  uv-managed installs (``uv tool install``) get ``uv tool upgrade``; bare
  pip installs fall back to the running interpreter's pip module.
  """
  uv = find_uv()
  if uv:
    return [uv, "tool", "upgrade", PACKAGE]
  return [sys.executable, "-m", "pip", "install", "--upgrade", PACKAGE]


def run_upgrade() -> tuple[bool, str]:
  """Run the upgrade; returns ``(success, detail)``.

  On failure the detail carries the command's last stderr/stdout line (or
  the exit code when silent). On success it carries the command's output —
  informational only; the caller knows the target version already.
  """
  try:
    proc = subprocess.run(upgrade_argv(), capture_output=True, text=True, check=False)
  except OSError as exc:
    return False, str(exc)
  if proc.returncode != 0:
    lines = [line for line in (proc.stderr or proc.stdout or "").splitlines() if line.strip()]
    return False, lines[-1] if lines else f"exit code {proc.returncode}"
  return True, (proc.stdout or "").strip()
