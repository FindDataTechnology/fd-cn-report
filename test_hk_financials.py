"""HK financial statements: the three statements must come from three
different upstream queries, and a failed statement must be explicit.

Red on the old implementation (one ``stock_financial_hk_report_em`` call
reused for income_statement / balance_sheet / cashflow).
"""
from __future__ import annotations

import sys
import types

import pandas as pd
import pytest

import hk_stock_client as H


def _fake_akshare(monkeypatch, *, failing: set[str] | None = None):
    calls: list[str] = []
    failing = failing or set()

    def report(symbol: str, indicator: str = "资产负债表", period: str = "年度"):
        calls.append(indicator)
        if indicator in failing:
            raise RuntimeError(f"upstream down for {indicator}")
        # One distinct column per statement so "same DataFrame" is visible.
        return pd.DataFrame({indicator: [1]})

    mod = types.SimpleNamespace(stock_financial_hk_report_em=report)
    monkeypatch.setitem(sys.modules, "akshare", mod)
    monkeypatch.setattr(H, "_STMT_CACHE", {})
    return calls


def test_three_statements_are_not_the_same_frame(monkeypatch):
    calls = _fake_akshare(monkeypatch)
    out = H.get_hk_financials("00700")

    cols = {k: tuple(v["columns"]) for k, v in out.items()}
    assert len(set(cols.values())) == 3, f"statements share columns: {cols}"
    assert set(calls) == {"利润表", "资产负债表", "现金流量表"}


def test_failed_statement_is_empty_with_reason(monkeypatch):
    _fake_akshare(monkeypatch, failing={"现金流量表"})
    out = H.get_hk_financials("00700")

    assert out["cashflow"]["data"] == []
    assert "reason" in out["cashflow"]
    assert out["income_statement"]["data"], "other statements must still be returned"


def test_cache_key_is_per_statement(monkeypatch):
    calls = _fake_akshare(monkeypatch)
    H.get_hk_financials("00700")
    H.get_hk_financials("00700")
    assert len(calls) == 3, "second call must hit the per-statement cache"


def test_statement_periods_align(monkeypatch):
    """Each table is requested for the same annual period."""
    periods: list[str] = []

    def report(symbol: str, indicator: str = "资产负债表", period: str = "年度"):
        periods.append(period)
        return pd.DataFrame({indicator: [1]})

    monkeypatch.setitem(
        sys.modules,
        "akshare",
        types.SimpleNamespace(stock_financial_hk_report_em=report),
    )
    monkeypatch.setattr(H, "_STMT_CACHE", {})
    H.get_hk_financials("00700")
    assert periods == ["年度", "年度", "年度"]
