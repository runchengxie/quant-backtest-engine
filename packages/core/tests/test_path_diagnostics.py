"""Descriptive diagnostics use explicit anchors and report undefined moments."""

import pandas as pd
import pytest

from quant_backtest_core.backtest.market_paths import (
    MarketPathSpec,
    fit_market_paths,
    generate_market_paths,
)
from quant_backtest_core.backtest.path_diagnostics import compare_path_diagnostics


def test_hand_correlations_counts_and_identity():
    times = pd.date_range("2026-01-01", periods=5, tz="UTC")
    rows = [
        dict(symbol=symbol, time=t, open=p, high=p, low=p, close=p, volume=v, amount=v * p)
        for symbol in ["A", "B"]
        for t, p, v in zip(times, [100, 110, 88, 105.6, 95.04], [1, 2, 3, 4, 5], strict=True)
    ]
    model = fit_market_paths(pd.DataFrame(rows), times[-1], MarketPathSpec(4, 7))
    path = generate_market_paths(
        model, pd.date_range("2026-02-01", periods=4, tz="UTC"), ["one"], {"A": 100, "B": 100}
    )["one"]
    report = compare_path_diagnostics(model, path, lags=(1, 8))
    assert report["model_hash"] == model.model_hash
    assert report["fit_cutoff"] == times[-1].isoformat()
    for name in ["source", "generated"]:
        data = report[name]
        assert data["assets"]["A"]["return_count"] == 4
        assert data["cross_asset_returns"]["A"]["B"] == {
            "value": pytest.approx(1),
            "count": 4,
            "status": "ok",
        }
        assert data["assets"]["A"]["return_lag"]["1"]["value"] == pytest.approx(-23 / 26)
        assert data["assets"]["A"]["return_lag"]["8"] == {
            "value": None,
            "count": 0,
            "status": "insufficient_observations",
        }
    assert report["source"] == report["generated"]
    duplicate_index = path.copy()
    duplicate_index.index = [0] * len(duplicate_index)
    assert compare_path_diagnostics(model, duplicate_index, lags=(1, 8)) == report


def test_constant_series_and_wrong_identity_are_explicit():
    times = pd.date_range("2026-01-01", periods=3, tz="UTC")
    source = pd.DataFrame(
        [
            dict(symbol="A", time=t, open=10, high=10, low=10, close=10, volume=0, amount=0)
            for t in times
        ]
    )
    model = fit_market_paths(source, times[-1], MarketPathSpec(1, 7))
    path = generate_market_paths(
        model, pd.date_range("2026-02-01", periods=3, tz="UTC"), ["flat"], {"A": 10}
    )["flat"]
    report = compare_path_diagnostics(model, path)
    assert report["source"]["assets"]["A"]["return_volume"]["status"] == "constant_series"
    assert report["source"]["assets"]["A"]["return_volume"]["value"] is None
    path.attrs["model_hash"] = "wrong"
    with pytest.raises(ValueError, match="identity"):
        compare_path_diagnostics(model, path)
