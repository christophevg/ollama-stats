"""Ollama API client and response shaping.

Thin wrapper around ``https://ollama.com/api`` (balance + usage endpoints)
with pure response-to-model mapping functions so the data layer is testable
without network or AppKit.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

API_BASE = "https://ollama.com/api"
DEFAULT_TIMEOUT = 10.0
MODEL_GROUPS_SHOWN = 8


@dataclass
class ModelUsage:
  """Per-model usage inside a reporting window."""

  model: str
  usage_usd: float
  request_count: int


@dataclass
class UsageTotals:
  """Usage totals for a reporting window (models listed separately)."""

  usage_usd: float
  request_count: int
  input_tokens: int
  output_tokens: int


@dataclass
class CreditBalance:
  """Credit-based plan state (balance + allowance)."""

  included_balance_usd: float
  allowance_usd: float | None
  purchased_usd: float | None
  resets_at: str | None


@dataclass
class QuotaBalance:
  """Legacy quota plan state (5h session + weekly remaining percents)."""

  session_remaining_pct: float
  weekly_remaining_pct: float
  session_resets_at: str | None
  weekly_resets_at: str | None


@dataclass
class BalanceSnapshot:
  """Everything the menubar needs after one refresh."""

  total_available_usd: float
  credit: CreditBalance | None = None
  quota: QuotaBalance | None = None
  usage: UsageTotals | None = None
  models: list[ModelUsage] = field(default_factory=list)
  updated_at: datetime | None = None


def fake_snapshot() -> BalanceSnapshot:
  """Static dataset for ``--fake`` mode: no network, fixed values."""
  now = datetime.now(UTC)
  return BalanceSnapshot(
    total_available_usd=38.0,
    quota=QuotaBalance(
      session_remaining_pct=62.0,
      weekly_remaining_pct=66.0,
      session_resets_at=(now + timedelta(hours=3, minutes=41)).isoformat(),
      weekly_resets_at=(now + timedelta(days=5, hours=2)).isoformat(),
    ),
    usage=UsageTotals(
      usage_usd=7.53,
      request_count=214,
      input_tokens=1_842_306,
      output_tokens=96_112,
    ),
    models=[
      ModelUsage(model="gpt-oss:20b", usage_usd=2.84, request_count=79),
      ModelUsage(model="qwen3-coder:480b-cloud", usage_usd=1.92, request_count=41),
      ModelUsage(model="glm-4.6:cloud", usage_usd=1.37, request_count=33),
      ModelUsage(model="deepseek-v3.1:671b-cloud", usage_usd=0.88, request_count=27),
      ModelUsage(model="llama4:scout", usage_usd=0.52, request_count=24),
    ],
    updated_at=now,
  )


class OllamaClient:
  """HTTP client for the ollama.com API (balance and usage endpoints)."""

  def __init__(self, api_key: str, timeout: float = DEFAULT_TIMEOUT, fake: bool = False) -> None:
    """Create the client.

    Args:
      api_key: Bearer token for the ollama.com API.
      timeout: Request timeout in seconds.
    """
    self._headers = {"Authorization": f"Bearer {api_key}"}
    self._timeout = timeout
    self.fake = fake

  def fetch_snapshot(self) -> BalanceSnapshot:
    """Fetch balance and usage data and shape it for the menubar.

    Returns:
      A :class:`BalanceSnapshot` with the parsed data.

    Raises:
      httpx.HTTPStatusError: On a 4xx/5xx response (401 → invalid key).
      httpx.TransportError: On network failure.
    """
    if self.fake:
      return fake_snapshot()

    with httpx.Client(base_url=API_BASE, headers=self._headers, timeout=self._timeout) as client:
      balance = client.get("/balance").raise_for_status().json()
      usage_24h = client.get("/usage", params={"range": "24h"}).raise_for_status().json()
      usage_7d = (
        client.get("/usage", params={"range": "7d", "group_by": "model"}).raise_for_status().json()
      )
    return parse_snapshot(balance, usage_24h, usage_7d)


def parse_snapshot(
  balance: dict[str, Any], usage_24h: dict[str, Any], usage_7d: dict[str, Any]
) -> BalanceSnapshot:
  """Map the three API payloads to a :class:`BalanceSnapshot`.

  Pure function — no HTTP, no AppKit — so tests feed fixture dicts. Handles
  both the credit-based plan (``balance_usd``) and the legacy quota plan
  (5h session / weekly percents).
  """
  included = balance.get("included", {})
  purchased_usd = (balance.get("purchased") or {}).get("balance_usd")

  credit: CreditBalance | None = None
  quota: QuotaBalance | None = None
  total_available_usd = 0.0
  if "balance_usd" in included:
    credit = CreditBalance(
      included_balance_usd=float(included["balance_usd"]),
      allowance_usd=(
        float(included["allowance_usd"]) if included.get("allowance_usd") is not None else None
      ),
      purchased_usd=purchased_usd,
      resets_at=(included.get("period") or {}).get("until"),
    )
    total_available_usd = credit.included_balance_usd + (credit.purchased_usd or 0.0)
  elif "session" in included or "weekly" in included:
    session = included.get("session") or {}
    weekly = included.get("weekly") or {}
    quota = QuotaBalance(
      session_remaining_pct=float(session.get("remaining_percent") or 0.0),
      weekly_remaining_pct=float(weekly.get("remaining_percent") or 0.0),
      session_resets_at=session.get("resets_at"),
      weekly_resets_at=weekly.get("resets_at"),
    )
    # Quota plans have no dollar balance; surface the session percent instead.
    total_available_usd = quota.session_remaining_pct

  usage = parse_usage(usage_24h)
  models = parse_model_groups(usage_7d)

  return BalanceSnapshot(
    total_available_usd=total_available_usd,
    credit=credit,
    quota=quota,
    usage=usage,
    models=models,
    updated_at=datetime.now(UTC),
  )


def parse_usage(payload: dict[str, Any]) -> UsageTotals | None:
  """Map a ``/usage`` payload to :class:`UsageTotals`, or ``None`` if empty."""
  totals = payload.get("totals", {})
  if not totals:
    return None
  return UsageTotals(
    usage_usd=float(totals.get("usage_usd", 0.0)),
    request_count=int(totals.get("request_count", 0)),
    input_tokens=int(totals.get("input_tokens", 0)),
    output_tokens=int(totals.get("output_tokens", 0)),
  )


def parse_model_groups(payload: dict[str, Any]) -> list[ModelUsage]:
  """Map a grouped ``/usage`` payload to the top models (7d window).

  Sorted by spend, descending, capped at :data:`MODEL_GROUPS_SHOWN`.
  """
  groups = payload.get("totals", {}).get("groups", [])
  models = [
    ModelUsage(
      model=str(group.get("model", "unknown")),
      usage_usd=float(group.get("usage_usd") or 0.0),
      request_count=int(group.get("request_count") or 0),
    )
    for group in groups
  ]
  return sorted(models, key=lambda m: m.usage_usd, reverse=True)[:MODEL_GROUPS_SHOWN]


def format_reset(iso_str: str | None) -> str:
  """Format an ISO reset timestamp as a human ``5d 4h`` / ``3h 12m`` string."""
  if not iso_str:
    return "?"
  try:
    reset = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
  except ValueError:
    return iso_str
  delta = reset - datetime.now(UTC)
  minutes = max(0, int(delta.total_seconds() // 60))
  days, rest_minutes = divmod(minutes, 24 * 60)
  hours, mins = divmod(rest_minutes, 60)
  if days:
    return f"{days}d {hours}h"
  if hours:
    return f"{hours}h {mins}m"
  return f"{mins}m"
