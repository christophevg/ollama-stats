"""Tests for ollama_stats.client: pure response-shaping logic."""

from datetime import UTC, datetime, timedelta

from ollama_stats.client import (
  MODEL_GROUPS_SHOWN,
  format_reset,
  parse_model_groups,
  parse_snapshot,
  parse_usage,
)

CREDIT_BALANCE = {
  "included": {
    "balance_usd": 7.25,
    "allowance_usd": 10.0,
    "period": {"until": "2026-12-31T23:59:59Z"},
  },
  "purchased": {"balance_usd": 2.5},
}

QUOTA_BALANCE = {
  "included": {
    "session": {"remaining_percent": 80, "resets_at": "2026-12-29T18:00:00Z"},
    "weekly": {"remaining_percent": 40, "resets_at": "2027-01-01T00:00:00Z"},
  },
  "purchased": {"balance_usd": None},
}

USAGE_24H = {
  "totals": {
    "usage_usd": 1.2345,
    "request_count": 42,
    "input_tokens": 1000,
    "output_tokens": 250,
  }
}

USAGE_7D = {
  "totals": {
    "groups": [
      {"model": "gpt-oss", "usage_usd": 0.5, "request_count": 10},
      {"model": "qwen3", "usage_usd": 2.0, "request_count": 20},
    ]
  }
}


class TestCreditPlans:
  def test_total_is_included_plus_purchased(self) -> None:
    snap = parse_snapshot(CREDIT_BALANCE, USAGE_24H, USAGE_7D)
    assert snap.total_available_usd == 7.25 + 2.5

  def test_credit_fields_are_mapped(self) -> None:
    snap = parse_snapshot(CREDIT_BALANCE, USAGE_24H, USAGE_7D)
    assert snap.credit is not None
    assert snap.credit.included_balance_usd == 7.25
    assert snap.credit.allowance_usd == 10.0
    assert snap.credit.purchased_usd == 2.5
    assert snap.quota is None

  def test_missing_purchased_defaults_to_zero(self) -> None:
    bal = {"included": {"balance_usd": 3.0}, "purchased": None}
    snap = parse_snapshot(bal, USAGE_24H, USAGE_7D)
    assert snap.total_available_usd == 3.0


class TestQuotaPlans:
  def test_percents_are_mapped(self) -> None:
    snap = parse_snapshot(QUOTA_BALANCE, USAGE_24H, USAGE_7D)
    assert snap.quota is not None
    assert snap.quota.session_remaining_pct == 80.0
    assert snap.quota.weekly_remaining_pct == 40.0
    assert snap.credit is None

  def test_quota_totalSurfaces_session_percent(self) -> None:
    snap = parse_snapshot(QUOTA_BALANCE, USAGE_24H, USAGE_7D)
    assert snap.total_available_usd == 80.0


class TestUsageParsing:
  def test_totals_are_mapped(self) -> None:
    usage = parse_usage(USAGE_24H)
    assert usage is not None
    assert usage.usage_usd == 1.2345
    assert usage.request_count == 42
    assert usage.input_tokens == 1000
    assert usage.output_tokens == 250

  def test_empty_payload_returns_none(self) -> None:
    assert parse_usage({}) is None

  def test_models_sorted_by_spend_desc(self) -> None:
    models = parse_model_groups(USAGE_7D)
    assert [m.model for m in models] == ["qwen3", "gpt-oss"]

  def test_models_capped_at_limit(self) -> None:
    many = {
      "totals": {
        "groups": [
          {"model": f"m{i}", "usage_usd": float(i), "request_count": i}
          for i in range(MODEL_GROUPS_SHOWN + 4)
        ]
      }
    }
    assert len(parse_model_groups(many)) == MODEL_GROUPS_SHOWN

  def test_snapshot_carries_usage_and_models(self) -> None:
    snap = parse_snapshot(CREDIT_BALANCE, USAGE_24H, USAGE_7D)
    assert snap.usage is not None
    assert snap.usage.usage_usd == 1.2345
    assert [m.model for m in snap.models] == ["qwen3", "gpt-oss"]


class TestFormatReset:
  def test_none_gives_placeholder(self) -> None:
    assert format_reset(None) == "?"

  def test_past_timestamp_clamps_to_now(self) -> None:
    assert format_reset("2000-01-01T00:00:00Z") == "0m"

  def test_invalid_string_passes_through(self) -> None:
    assert format_reset("not-a-date") == "not-a-date"

  def test_days_format_as_d_h(self) -> None:
    soon = (datetime.now(UTC) + timedelta(days=1, hours=13)).isoformat()
    assert format_reset(soon) == "1d 12h"
