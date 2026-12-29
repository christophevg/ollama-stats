"""Login-startup management via a macOS LaunchAgent.

``install`` writes ``~/Library/LaunchAgents/<label>.plist`` and bootstraps
the agent into the GUI launchd domain; ``uninstall`` bootstraps it out and
removes the plist; ``status`` reports installed/running state. Only plist
rendering is pure — the ``launchctl`` invocations require macOS.
"""

from __future__ import annotations

import fcntl
import os
import shutil
import subprocess
import sys
from pathlib import Path

LABEL = "com.christophevg.ollama-stats"
PLIST_TEMPLATE = "plist_template.xml"


def plist_path() -> Path:
  """Path of the LaunchAgent plist."""
  return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def gui_domain() -> str:
  """The per-user GUI launchd domain, e.g. ``gui/501``."""
  return f"gui/{os.getuid()}"


def resolve_program() -> list[str]:
  """Resolve the argv that launchd should run.

  Prefers the installed ``ollama-stats`` console script on PATH; falls back
  to ``<python> -m ollama_stats`` which works for editable/dev installs.

  Returns:
    Program argv (list form, so launchd needs no shell).
  """
  script = shutil.which("ollama-stats")
  if script:
    return [script, "run"]
  return [sys.executable, "-m", "ollama_stats"]


def render_plist(program: list[str], log_file: Path) -> str:
  """Render the LaunchAgent plist XML.

  Pure function (no filesystem, no launchctl) so it is unit-testable.

  Args:
    program: Program argv to run.
    log_file: Where launchd redirects stdout/stderr.

  Returns:
    Plist XML string.
  """
  args_xml = "\n".join(f"    <string>{arg}</string>" for arg in program)
  return f"""\
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
  <dict>
    <key>Label</key>
    <string>{LABEL}</string>
    <key>ProgramArguments</key>
    <array>
{args_xml}
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>StandardOutPath</key>
    <string>{log_file}</string>
    <key>StandardErrorPath</key>
    <string>{log_file}</string>
    <key>ProcessType</key>
    <string>Interactive</string>
  </dict>
</plist>
"""


def _launchctl(*args: str) -> subprocess.CompletedProcess[str]:
  """Run launchctl, raising :class:`LauncherError` on failure."""
  try:
    proc = subprocess.run(["launchctl", *args], capture_output=True, text=True, check=False)
  except FileNotFoundError as exc:
    msg = "launchctl not available (not on macOS?)"
    raise LauncherError(msg) from exc
  if proc.returncode != 0:
    detail = (proc.stderr or proc.stdout or "").strip()
    msg = f"launchctl {' '.join(args)} failed: {detail}"
    raise LauncherError(msg)
  return proc


def install() -> Path:
  """Install and bootstrap the LaunchAgent.

  Returns:
    The plist path that was written.
  """
  log_file = Path.home() / "Library" / "Logs" / "ollama-stats.log"
  content = render_plist(resolve_program(), log_file)

  target = plist_path()
  target.parent.mkdir(parents=True, exist_ok=True)
  # Owner-only: the plist names interpreter paths, treat as private config.
  target.write_text(content)
  target.chmod(0o600)

  # Replace a possibly-loaded stale definition; a first-ever install has
  # nothing loaded, and bootout then exits nonzero — that is not an error.
  try:
    _launchctl("bootout", f"{gui_domain()}/{LABEL}")
  except LauncherError:
    pass
  _launchctl("bootstrap", gui_domain(), str(target))
  return target


def uninstall() -> None:
  """Remove the plist, then bootstrap the agent out (if loaded).

  Order matters: the plist goes FIRST so that persisted state is OFF even
  if bootout kills the very process making this call (a LaunchAgent
  instance disabling itself dies mid-``bootout`` — the plist must already
  be gone by then, or the next start re-reads a stale ON state).
  """
  target = plist_path()
  if target.exists():
    target.unlink()
  try:
    _launchctl("bootout", f"{gui_domain()}/{LABEL}")
  except LauncherError:
    pass  # not currently loaded — nothing to unload


def status() -> dict[str, str | bool | None]:
  """Report LaunchAgent state.

  Returns:
    Mapping with ``plist`` (path or ``None``), ``installed`` and ``loaded``.
  """
  target = plist_path()
  installed = target.exists()
  loaded = False
  try:
    proc = _launchctl("print", f"{gui_domain()}/{LABEL}")
    loaded = "state =" in (proc.stdout or "")
  except LauncherError:
    loaded = False  # not loaded (also covers plist-less "not installed")
  return {"plist": str(target) if installed else None, "installed": installed, "loaded": loaded}


LOCK_DIR = "Application Support/ollama-stats"


def instance_lock_path() -> Path:
  """Path of the single-instance lock file."""
  return Path.home() / LOCK_DIR / "instance.lock"


def acquire_instance_lock() -> int | None:
  """Take a non-blocking exclusive lock so only one app instance runs.

  Uses ``fcntl.flock`` (auto-released when the process dies), so a crashed
  instance never leaves a stale lock behind. Call ``os.close(fd)`` to
  release; the fd stays open for the process lifetime.

  Returns:
    The lock fd (keep open), or ``None`` when another instance holds it.
  """
  path = instance_lock_path()
  path.parent.mkdir(parents=True, exist_ok=True)
  fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
  try:
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
  except OSError:
    os.close(fd)
    return None
  return fd


class LauncherError(RuntimeError):
  """Raised when a launchctl operation fails."""
