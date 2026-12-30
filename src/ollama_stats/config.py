"""Configuration for ollama-stats.

Resolution comes from three sources, in this order (first hit wins):

1. Config file value — ``~/.ollama-stats.toml`` (or ``./ollama-stats.toml``),
   loaded via Clevis, including ``${keyring:service/username}`` interpolation.
2. System keyring — ``keyring.get_password("ollama-stats", "api-key")``.
3. Environment variable — ``OLLAMA_API_KEY``.

The "Set the API key…" menu item stores a key in the system keyring under
the same service/username pair, so it composes with both resolution 1 and 2.
"""

import getpass
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path

from clevis import get_config

KEYRING_SERVICE = "ollama-stats"
KEYRING_USERNAME = "api-key"
ENV_VAR_NAME = "OLLAMA_API_KEY"
USER_CONFIG_NAME = ".ollama-stats.toml"


class ConfigError(RuntimeError):
  """Raised when the configuration cannot be loaded at all."""


@dataclass
class OllamaConfig:
  """Ollama API and behaviour settings (``[ollama]`` section)."""

  api_key: str | None = None
  poll_seconds: int = 60
  """Polling interval in seconds; the /api/balance endpoint allows 10 req/min."""
  notify_below_usd: float | None = None
  """Notify when the available balance drops below this amount (USD)."""


@dataclass
class Config:
  """Root configuration schema for ollama-stats.

  The ``ollama`` section is optional so that a missing config file loads
  pure defaults (first run!) instead of failing with a "required field"
  error — first-run help is handled by the setup wizard in ``cli.py``.
  """

  ollama: OllamaConfig = field(default_factory=OllamaConfig)


def user_config_path() -> str:
  """Path of the user config file clevis reads (``~/.ollama-stats.toml``)."""
  return str(Path.home() / USER_CONFIG_NAME)


def load_config() -> Config:
  """Load configuration via Clevis.

  Uses library mode (``cli=False``) so ``sys.argv`` is never parsed — the
  console entry point has its own argument handling. A dangling or
  unresolvable ``${keyring:...}`` placeholder degrades to defaults (the app
  then shows the "Set the API key" state) rather than crashing the menubar.

  Returns:
    The loaded (or default) configuration.

  Raises:
    ConfigError: When no usable configuration can be constructed.
  """
  try:
    return get_config(Config, name="ollama-stats", cli=False)
  except Exception as exc:  # noqa: BLE001 - degrade to a usable default app state
    # KeyringError (missing keyring entry for a ${keyring:...} placeholder)
    # and TOML/security errors from Clevis all land here; the app shows the
    # "Set the API key" state and the terminal stderr carries the detail.
    print(f"ollama-stats: configuration problem: {exc}", file=sys.stderr)
    return Config(ollama=OllamaConfig())


def get_api_key(config: Config | None = None) -> str | None:
  """Resolve the Ollama API key: config file → keyring → environment.

  Args:
    config: Already-loaded configuration; loaded on demand when omitted.

  Returns:
    The resolved API key, or ``None`` when no source provides one.
  """
  if config is None:
    config = load_config()
  if config.ollama.api_key:
    return config.ollama.api_key
  key = _keyring_lookup()
  if key:
    return key
  return os.environ.get(ENV_VAR_NAME, "").strip() or None


def _keyring_lookup() -> str | None:
  """Best-effort keyring read; missing backend or entry is not an error."""
  try:
    import keyring

    return keyring.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
  except Exception:  # noqa: BLE001 - no backend, locked keychain, missing entry
    return None


def store_api_key(api_key: str) -> None:
  """Persist an API key in the system keyring (used by the in-app prompt)."""
  import keyring

  keyring.set_password(KEYRING_SERVICE, KEYRING_USERNAME, api_key)


CONFIG_TEMPLATE = """\
# ollama-stats configuration (~/.ollama-stats.toml)
# Created by the first-run wizard. All values are optional.

[ollama]
# API key: stored in the macOS keychain (service 'ollama-stats',
# user 'api-key'), referenced here so it is only ever read at launch:
api_key = "${keyring:ollama-stats/api-key}"

# Polling interval in seconds; /api/balance allows 10 req/min.
poll_seconds = 60

# Notify when the available balance drops below this amount (USD):
# notify_below_usd = 3.0
"""


def user_config_exists() -> bool:
  """True when ``~/.ollama-stats.toml`` already exists."""
  return os.path.exists(user_config_path())


def scaffold_user_config(include_key_ref: bool = True) -> str:
  """Create ``~/.ollama-stats.toml`` from the template, chmod 0600.

  Never overwrites: returns the rendered path, writing only when absent.
  With ``include_key_ref=False`` the keyring line is written commented-out,
  so a skip-the-key first run never leaves a dangling keyring reference.
  """
  path = user_config_path()
  if not os.path.exists(path):
    template = CONFIG_TEMPLATE
    if not include_key_ref:
      template = template.replace('api_key = "${keyring:', '# api_key = "${keyring:')
    with open(path, "x", encoding="utf-8") as fh:
      fh.write(template)
    os.chmod(path, 0o600)
  return path


def setup_first_run() -> Config | None:
  """Interactive first-run setup (terminal): key → keychain → config file.

  Runs only when there is no API key anywhere and no user config file yet
  and stdin is a TTY (the LaunchAgent case is never interactive: it skips
  straight to the in-app "Set the API key…" item).

  Returns:
    The freshly loaded configuration, or ``None`` when setup was skipped.
  """
  if not sys.stdin.isatty():
    return None

  print("Welcome to ollama-stats! 👋")
  print("Let's set up your Ollama API key (found at https://ollama.com/settings/keys).")
  try:
    api_key = getpass.getpass("API key (leave empty to skip): ").strip()
  except (KeyboardInterrupt, EOFError):
    print()
    return None
  if api_key:
    try:
      store_api_key(api_key)
      print("✓ API key stored in your keychain (service 'ollama-stats').")
    except Exception as exc:  # noqa: BLE001 - backend can be missing/locked
      print(f"! Could not store the key in the keychain ({exc});")
      print("  the app will still ask via its 'Set the API key…' menu item.")
    scaffold_user_config(include_key_ref=True)
  else:
    print("Skipped for now — use the app's 'Set the API key…' menu item later.")
    scaffold_user_config(include_key_ref=False)
  print(f"✓ Config scaffolded at {user_config_path()} (0600, edit freely).")
  return load_config()
