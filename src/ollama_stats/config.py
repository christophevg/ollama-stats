"""Configuration for ollama-stats.

Resolution comes from three sources, in this order (first hit wins):

1. Config file value — ``~/.ollama-stats.toml`` (or ``./ollama-stats.toml``),
   loaded via Clevis, including ``${keyring:service/username}`` interpolation.
2. System keyring — ``keyring.get_password("ollama-stats", "api-key")``.
3. Environment variable — ``OLLAMA_API_KEY``.

The "Set API Key…" menu item stores a key in the system keyring under the
same service/username pair, so it composes with both resolution 1 and 2.
"""

import os
import sys
from dataclasses import dataclass

from clevis import get_config

KEYRING_SERVICE = "ollama-stats"
KEYRING_USERNAME = "api-key"
ENV_VAR_NAME = "OLLAMA_API_KEY"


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
  """Root configuration schema for ollama-stats."""

  ollama: OllamaConfig


def load_config() -> Config:
  """Load configuration via Clevis.

  Uses library mode (``cli=False``) so ``sys.argv`` is never parsed — the
  console entry point has its own argument handling. A dangling or
  unresolvable ``${keyring:...}`` placeholder degrades to defaults (the app
  then shows the "Set API Key" state) rather than crashing the menubar.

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
    # "Set API Key" state and the terminal stderr carries the detail.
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
