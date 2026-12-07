"""Descriptive comparisons of frozen source and synthetic return/liquidity paths.

No fitting, hypothesis tests, probability calibration or execution occurs here.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

import pandas as pd  # type: ignore[import-untyped]

from .market_paths import _FIELDS, FrozenPathModel, _clock, _validate_bar


def _correlation(left: list[float], right: list[float]) -> dict:
    count = len(left)
    if count < 2:
        return {"value": None, "count": count, "status": "insufficient_observations"}
    # Scale before centering to avoid overflowing squares for large finite inputs.
    xscale = max(abs(value) for value in left) or 1.0
    yscale = max(abs(value) for value in right) or 1.0
    x = [value / xscale for value in left]
    y = [value / yscale for value in right]
    xmean, ymean = math.fsum(x) / count, math.fsum(y) / count
    x = [value - xmean for value in x]
    y = [value - ymean for value in y]
    xx, yy = math.fsum(value * value for value in x), math.fsum(value * value for value in y)
    if xx == 0 or yy == 0:
        return {"value": None, "count": count, "status": "constant_series"}
    value = math.fsum(a * b for a, b in zip(x, y, strict=True)) / math.sqrt(xx * yy)
    return {"value": max(-1.0, min(1.0, value)), "count": count, "status": "ok"}


def _describe(series: dict, lags: tuple[int, ...]) -> dict:
    assets = {}
    for symbol, (returns, volume, amount) in series.items():
        absolute = [abs(value) for value in returns]
        assets[symbol] = {
            "return_count": len(returns),
            "return_lag": {str(lag): _correlation(returns[:-lag], returns[lag:]) for lag in lags},
            "absolute_return_lag": {
                str(lag): _correlation(absolute[:-lag], absolute[lag:]) for lag in lags
            },
            "return_volume": _correlation(returns, volume),
            "absolute_return_volume": _correlation(absolute, volume),
            "return_amount": _correlation(returns, amount),
            "absolute_return_amount": _correlation(absolute, amount),
        }
    return {
        "assets": assets,
        "cross_asset_returns": {
            left: {right: _correlation(series[left][0], series[right][0]) for right in series}
            for left in series
        },
    }


def compare_path_diagnostics(
    model: FrozenPathModel, path: pd.DataFrame, *, lags: Sequence[int] = (1,)
) -> dict:
    """Compare aligned simple returns and raw liquidity; all correlations are Pearson.

    Source returns exclude its anchor clock. Generated returns include the first
    bar using the declared initial price. Amount is nominal and changes with price
    scaling; its correlation need not match the source even with identical draws.
    Each record has paired sample count and explicit undefined-value status.
    """
    lags = tuple(lags)
    if (
        not lags
        or any(type(lag) is not int or lag <= 0 for lag in lags)
        or len(set(lags)) != len(lags)
    ):
        raise ValueError("unique positive integer lags required")
    if (
        path.attrs.get("model_hash") != model.model_hash
        or path.attrs.get("source_hash") != model.source_hash
    ):
        raise ValueError("path identity must match frozen model")
    if not {"symbol", "time", *_FIELDS} <= set(path) or path.empty:
        raise ValueError("nonempty OHLC liquidity path required")
    # Row labels carry no market semantics; concatenated frames may repeat them.
    path = path.reset_index(drop=True)
    anchors = path.attrs.get("initial_prices", {})
    if set(anchors) != set(model.symbols):
        raise ValueError("path initial prices must match model symbols")
    clocks = path.time.map(_clock)
    if clocks.min() <= model.cutoff:
        raise ValueError("generated observations must follow fit cutoff")
    if path.duplicated(["symbol", "time"]).any() or set(path.symbol) != set(model.symbols):
        raise ValueError("balanced unique model symbols required")
    source, generated = {}, {}
    expected_times = sorted(clocks.unique())
    for asset, symbol in enumerate(model.symbols):
        returns, volume, amount = [], [], []
        for index in range(1, len(model.bars)):
            bar = model.bars[index][asset]
            returns.append(bar[3] / model.bars[index - 1][asset][3] - 1)
            volume.append(bar[4])
            amount.append(bar[5])
        source[symbol] = returns, volume, amount
        rows = path.loc[path.symbol == symbol].copy()
        rows["time"] = clocks.loc[rows.index]
        rows = rows.sort_values("time")
        if rows.time.tolist() != expected_times:
            raise ValueError("balanced aligned path required")
        previous = float(anchors[symbol])
        if not math.isfinite(previous) or previous <= 0:
            raise ValueError("positive finite initial prices required")
        returns, volume, amount = [], [], []
        for raw in rows.loc[:, _FIELDS].itertuples(index=False, name=None):
            bar = tuple(float(value) for value in raw)
            _validate_bar(bar, generated=True)
            returns.append(bar[3] / previous - 1)
            volume.append(bar[4])
            amount.append(bar[5])
            previous = bar[3]
        generated[symbol] = returns, volume, amount
    if any(
        not math.isfinite(value)
        for data in (source, generated)
        for triple in data.values()
        for value in triple[0]
    ):
        raise ValueError("finite simple returns required")
    return {
        "evidence": "descriptive_generator_comparison_not_calibration",
        "source_hash": model.source_hash,
        "model_hash": model.model_hash,
        "generator_version": model.generator_version,
        "generation_hash": path.attrs.get("generation_hash"),
        "fit_cutoff": model.cutoff.isoformat(),
        "source_start": model.source_times[0],
        "source_end": model.source_times[-1],
        "generated_start": expected_times[0].isoformat(),
        "generated_end": expected_times[-1].isoformat(),
        "lags": list(lags),
        "lag_units": "observations",
        "source": _describe(source, lags),
        "generated": _describe(generated, lags),
    }
