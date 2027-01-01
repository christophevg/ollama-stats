"""The ollama-stats menubar app (macOS, rumps + AppKit).

Combines the data layer of the original make_3 experiment (Ollama
balance/usage polling, menu build) with the make_2 visualization (an
NSImage bar widget in the menu bar itself). Also provides: a balance-drop
notification, an in-app API key prompt stored in the system keyring, and
LaunchAgent startup management hooks.
"""

from __future__ import annotations

import sys
import webbrowser
from datetime import datetime
from typing import Any

import httpx
import rumps

from . import __version__ as APP_VERSION
from . import bar, config, launcher, updates
from .bar import BarRow
from .client import BalanceSnapshot, OllamaClient, format_reset

APP_NAME = "ollama-stats"


class OllamaStatsApp(rumps.App):
  """The menubar application."""

  def __init__(
    self,
    poll_seconds: int = 60,
    notify_below_usd: float | None = None,
    fake: bool = False,
  ) -> None:
    """Create the app.

    Args:
      poll_seconds: Polling interval for the Ollama API.
      notify_below_usd: Balance threshold for the drop notification.
      fake: Render a fixed fake dataset; no network, no API key.
    """
    super().__init__("", quit_button="Quit")
    self.notify_below_usd = notify_below_usd
    self.fake = fake
    self.client: OllamaClient | None = None
    self._status_item: Any | None = None
    self._last_available: float | None = None

    self.balance_item = rumps.MenuItem("Balance: …")
    self.session_item = rumps.MenuItem("Session: —")
    self.usage_24h_item = rumps.MenuItem("24h Spend: …")
    self.tokens_24h_item = rumps.MenuItem("24h Tokens: —")
    self.models_menu = rumps.MenuItem("Top Models (7d)")
    self.models_menu.add(rumps.MenuItem("Loading…"))
    self.startup_item = rumps.MenuItem("Startup: …")
    self.status_item = rumps.MenuItem("Last update: never")
    self.key_item = rumps.MenuItem("Set the API key…", callback=self.on_set_key)
    self.update_item = rumps.MenuItem("Check for Updates…", callback=self.on_check_updates)
    self._update_remote_version: str | None = None

    self.menu = [
      self.balance_item,
      self.session_item,
      rumps.separator,
      self.usage_24h_item,
      self.tokens_24h_item,
      self.models_menu,
      rumps.separator,
      self.key_item,
      self.startup_item,
      rumps.MenuItem("Refresh Now", callback=self.on_refresh),
      self.status_item,
      rumps.separator,
      rumps.MenuItem(f"Version {APP_VERSION}", callback=None),
      self.update_item,
      rumps.MenuItem("GitHub Project…", callback=self.on_open_project),
    ]
    self.startup_item.set_callback(self.on_startup)
    self._refresh_startup_item()

    self.update_timer = rumps.Timer(self.on_update_timer, 6 * 3600)
    self.update_timer.start()
    self.on_check_updates()

    self.timer = rumps.Timer(self.on_refresh, poll_seconds)
    self.timer.start()
    self.on_refresh()

  # ------------------------------------------------------------------ #
  # Refresh / data                                                      #
  # ------------------------------------------------------------------ #

  def on_refresh(self, _sender: Any = None) -> None:
    """Timer/menu callback: fetch a snapshot, update title, menu, notify."""
    try:
      key = config.get_api_key()
    except Exception as exc:  # noqa: BLE001 - degrade to the no-key state
      key = None
      print(f"ollama-stats: key resolution failed: {exc}", file=sys.stderr)

    self.key_item.title = "Change the API key…" if key else "Set the API key…"
    if not key and not self.fake:
      self._apply_no_key_state()
      return

    self.client = OllamaClient(api_key=key or "fake", fake=self.fake)

    try:
      snapshot = self.client.fetch_snapshot()
    except httpx.HTTPStatusError as exc:
      self._apply_error_state(f"HTTP {exc.response.status_code}")
      return
    except httpx.TransportError as exc:
      self._apply_error_state(type(exc).__name__)
      return
    self._apply_snapshot(snapshot)

  def _apply_no_key_state(self) -> None:
    """Menu bar / menu state when no API key is configured."""
    self.title = bar.title_text_for_no_key()
    self.balance_item.title = "API key: not set — use “Set the API key…”"
    self.session_item.title = "Session: —"
    self.usage_24h_item.title = "24h Spend: —"
    self.tokens_24h_item.title = "24h Tokens: —"
    self.models_menu.clear()
    self.models_menu.add(rumps.MenuItem("No data — set an API key first"))
    self.status_item.title = "Last update: never"

  def _apply_error_state(self, detail: str) -> None:
    """Menu bar / menu state after a failed fetch."""
    self.title = bar.title_text_for_error(detail)
    self.status_item.title = f"Error: {detail} ({datetime.now().strftime('%H:%M:%S')})"

  def _apply_snapshot(self, snapshot: BalanceSnapshot) -> None:
    """Update the menu bar visual and all menu items from a snapshot."""
    credit_plan = snapshot.credit is not None
    self.title = bar.title_text_for_snapshot(
      snapshot.total_available_usd,
      credit_plan,
      (100.0 - snapshot.quota.session_remaining_pct if snapshot.quota is not None else None),
    )

    if snapshot.credit is not None:
      credit = snapshot.credit
      allowance = f" / ${credit.allowance_usd:.2f}" if credit.allowance_usd else ""
      self.balance_item.title = f"Included: ${credit.included_balance_usd:.2f}{allowance}"
      if credit.purchased_usd is not None:
        self.session_item.title = f"Purchased Credits: ${credit.purchased_usd:.2f}"
      else:
        self.session_item.title = f"Resets in: {format_reset(credit.resets_at)}"
    elif snapshot.quota is not None:
      quota = snapshot.quota
      self.balance_item.title = (
        f"5h Session: {quota.session_remaining_pct:.0f}% left "
        f"(resets {format_reset(quota.session_resets_at)})"
      )
      self.session_item.title = (
        f"Weekly: {quota.weekly_remaining_pct:.0f}% left "
        f"(resets {format_reset(quota.weekly_resets_at)})"
      )

    if snapshot.usage is not None:
      usage = snapshot.usage
      self.usage_24h_item.title = (
        f"24h: ${usage.usage_usd:.4f} ({usage.request_count} reqs)"
        if usage.usage_usd > 0
        else f"24h: {usage.request_count} reqs"
      )
      has_tokens = (usage.input_tokens, usage.output_tokens) != (0, 0)
      self.tokens_24h_item.hidden = not has_tokens
      if has_tokens:
        self.tokens_24h_item.title = (
          f"24h Tokens: {usage.input_tokens:,} in / {usage.output_tokens:,} out"
        )

    self.models_menu.clear()
    if snapshot.models:
      for model in snapshot.models:
        self.models_menu.add(
          rumps.MenuItem(
            f"{model.model}: ${model.usage_usd:.4f} ({model.request_count})"
            if model.usage_usd > 0
            else f"{model.model} ({model.request_count})"
          )
        )
    else:
      self.models_menu.add(rumps.MenuItem("No cloud usage in last 7d"))

    self._update_menubar_image(snapshot)

    if snapshot.updated_at is not None:
      self.status_item.title = f"Updated: {snapshot.updated_at.strftime('%H:%M:%S')}"

    self._notify_if_needed(snapshot)

  # ------------------------------------------------------------------ #
  # Visualization (make_2-derived bar widget)                           #
  # ------------------------------------------------------------------ #

  def _get_status_item(self) -> Any | None:
    """Locate the NSStatusItem behind this rumps.App (private API probe)."""
    if self._status_item is not None:
      return self._status_item
    nsapp = getattr(self, "_nsapp", None)
    for attr in ("nsstatusitem", "status_bar_item", "_statusitem"):
      item = getattr(nsapp, attr, None) or getattr(self, attr, None)
      if item is not None:
        self._status_item = item
        return item
    return None

  def _update_menubar_image(self, snapshot: BalanceSnapshot) -> None:
    """Render the bar-widget image rows into the menu bar button.

    Only ~2 rows are visible in the menu bar, so rows stay within that:
    credit plans show the amount + a fill-as-you-spend balance bar; quota
    plans show session/weekly bars that fill as usage grows.
    """
    item = self._get_status_item()
    if item is None or not hasattr(item, "button"):
      return  # keep the plain title fallback

    rows: list[BarRow] = []
    if snapshot.credit is not None:
      avail = snapshot.total_available_usd
      rows.append(BarRow(label=f"${avail:.2f}", pct=None))
      allowance = snapshot.credit.allowance_usd
      if allowance:
        used_pct = min(100.0, (allowance - avail) / allowance * 100)
        rows.append(BarRow(label="balance", pct=max(0.0, used_pct)))
    elif snapshot.quota is not None:
      rows.append(
        BarRow(
          label="session",
          pct=100.0 - snapshot.quota.session_remaining_pct,
        )
      )
      rows.append(BarRow(label="weekly", pct=100.0 - snapshot.quota.weekly_remaining_pct))

    self.title = ""  # plain title would fight the image
    item.button().setImage_(bar.make_bar_image(rows))
    item.button().setImagePosition_(1)  # NSImageOnly

  # ------------------------------------------------------------------ #
  # Actions                                                             #
  # ------------------------------------------------------------------ #

  def on_set_key(self, _sender: Any = None) -> None:
    """Menu callback: prompt for an API key, store it in the system keyring."""
    window = rumps.Window(
      message=(
        "Paste your Ollama API key.\n"
        "Stored in the macOS keychain as service ‘ollama-stats’,\n"
        "user ‘api-key’."
      ),
      title="Set Ollama API key",
      default_text="",
      ok="Save",
      cancel=True,  # Cancel button + Esc binding; clicked == 0 → treated as abort
      dimensions=(420, 30),
      secure=True,
    )
    response = window.run()
    if not response.clicked:
      return
    text = (response.text or "").strip()
    if not text:
      return
    try:
      config.store_api_key(text)
    except Exception as exc:  # noqa: BLE001 - keyring backends can fail
      print(f"ollama-stats: keyring store failed: {exc}", file=sys.stderr)
      self.balance_item.title = "Keyring write failed — see log"
      return
    self.on_refresh()

  # ------------------------------------------------------------------ #
  # Self-update                                                          #
  # ------------------------------------------------------------------ #

  def on_update_timer(self, _sender: Any = None) -> None:
    """Periodic (≈6h) update check; never nudges more than once per cycle."""
    self.on_check_updates()

  def on_check_updates(self, _sender: Any = None) -> None:
    """Compare the running version against PyPI and morph the menu item."""
    remote = updates.latest_version()
    if remote is None:
      return  # network/schema trouble — keep whatever the menu shows now
    self._update_remote_version = remote
    if updates.is_newer(APP_VERSION, remote):
      self.update_item.title = f"Upgrade to {remote}…"
      self.update_item.set_callback(self.on_upgrade)
    else:
      self._update_remote_version = None
      self.update_item.title = "Check for Updates…"
      self.update_item.set_callback(self.on_check_updates)

  def on_upgrade(self, _sender: Any = None) -> None:
    """Run uv/pip upgrade; report outcome in the menu, notify on success."""
    ok, detail = updates.run_upgrade()
    if ok:
      target = self._update_remote_version or ""
      self._update_remote_version = None
      self.update_item.title = f"Version {target} downloaded — restart to apply"
      self.update_item.set_callback(self.on_check_updates)
      self._notify(
        "Updated",
        f"ollama-stats {target} downloaded — quit and relaunch to apply.",
      )
    else:
      self.update_item.title = f"Upgrade failed: {detail}"

  def on_open_project(self, _sender: Any = None) -> None:
    """Menu callback: open the GitHub project page in the default browser."""
    webbrowser.open("https://github.com/christophevg/ollama-stats")

  def _refresh_startup_item(self) -> None:
    """Set the Startup menu label + state indicator from launchctl reality."""
    try:
      installed = bool(launcher.status()["installed"])
    except launcher.LauncherError as exc:
      self.startup_item.title = f"Startup: error ({exc})"
      return
    self.startup_item.title = "Disable at start" if installed else "Enable at start"

  def _notify(self, subtitle: str, body: str) -> None:
    """Send a macOS notification, or log when the runtime can't (no bundle).

    rumps notifications require a real .app bundle (CFBundleIdentifier);
    running unbundled — terminal, uv tool, or the LaunchAgent plist — the
    notification center setup raises. The fallback depends on where the
    user can act on it: an interactive terminal stays silent (the banner
    simply doesn't appear and there is nothing the user can do about it),
    while a redirected stderr — the LaunchAgent's
    ``~/Library/Logs/ollama-stats.log`` — gets a compact one-line note so
    the dropped event is visible to whoever goes looking in the log.
    """
    try:
      rumps.notification(APP_NAME, subtitle, body)
    except Exception:
      if sys.stderr.isatty():
        return
      print(f"[notify unavailable] {subtitle}", file=sys.stderr)

  def on_startup(self, _sender: Any = None) -> None:
    """Menu callback: toggle LaunchAgent login startup."""
    try:
      installed = bool(launcher.status()["installed"])
    except launcher.LauncherError as exc:
      self.status_item.title = f"Startup status failed: {exc}"
      return
    if installed:
      try:
        launcher.uninstall()
      except launcher.LauncherError as exc:
        self.status_item.title = f"Startup uninstall failed: {exc}"
        return
      self._notify("Startup", "Login startup disabled")
    else:
      try:
        launcher.install()
      except launcher.LauncherError as exc:
        self.status_item.title = f"Startup install failed: {exc}"
        return
      self._notify("Startup", "Login startup enabled (next login)")
    self._refresh_startup_item()

  # ------------------------------------------------------------------ #
  # Notification                                                        #
  # ------------------------------------------------------------------ #

  def _notify_if_needed(self, snapshot: BalanceSnapshot) -> None:
    """Notify once when the balance crosses below the configured threshold.

    Only fires for credit plans (quota plans have no USD balance). The
    first refresh only sets the baseline — no notification on startup.
    """
    if self.notify_below_usd is None or snapshot.credit is None:
      return
    previous = self._last_available
    self._last_available = snapshot.total_available_usd
    if previous is None:
      return
    crossed = previous >= self.notify_below_usd > snapshot.total_available_usd
    if crossed:
      self._notify(
        "Balance low",
        f"${snapshot.total_available_usd:.2f} remaining (below ${self.notify_below_usd:.2f})",
      )


def run() -> None:
  """Console entry point: parse argv, load config, start the app."""
  from .cli import run_cli

  run_cli()
