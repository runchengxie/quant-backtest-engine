"""Generate a deterministic teaching grid with the minute financial owner."""

import argparse
import hashlib
import itertools
import json
import resource
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd
from quant_backtest_core._minute.minute_execution import (
    MinuteExecutionConfig,
    simulate_minute_execution,
)
from quant_backtest_core.backtest.impact import LinearImpact

# One synthetic stock. The first two closes and the decision are common.
PATHS = {
    "rally": (10, 10, 10.8, 11.5),
    "reversal": (10, 10, 10.8, 9.8),
    "fall": (10, 10, 9.2, 8.5),
    "thin": (10, 10, 10.8, 11.5),
    "locked": (10, 10, 9, 8.1),
}


def replay(key):
    capital, participation, weight, path, latency, fee, impact = key
    bars, targets = [], []
    for day, price in enumerate(PATHS[path]):
        start = pd.Timestamp("2026-01-05 09:30", tz="Asia/Shanghai") + pd.Timedelta(
            days=day
        )
        if day in (0, 2):
            targets.append(
                {
                    "symbol": "A",
                    "decision_time": start,
                    "entry_time": start + pd.Timedelta(minutes=1),
                    "weight": 0.5 if day == 0 else weight / 100,
                }
            )
        for minute in (0, 3, 6):
            volume = 300 if path == "thin" and day >= 2 else 1000
            bars.append(
                {
                    "symbol": "A",
                    "time": start + pd.Timedelta(minutes=minute),
                    "open": price,
                    "high": price,
                    "low": price,
                    "close": price,
                    "up_limit": 15.0,
                    "down_limit": price if path == "locked" and day >= 2 else 5.0,
                    "volume": volume,
                    "amount": volume * price,
                    "tradable": True,
                }
            )
    frame, tape = pd.DataFrame(targets), pd.DataFrame(bars)
    config = MinuteExecutionConfig(
        initial_cash=capital,
        participation_rate=participation / 100,
        buy_fee_bp=fee,
        sell_fee_bp=fee,
        latency_minutes=latency,
        lot_size=100,
        execution_minutes=10,
    )
    result = simulate_minute_execution(
        frame,
        tape,
        config,
        impact_model=LinearImpact(permanent=0.0001) if impact else None,
    )
    return {
        "capital": capital,
        "participation": participation,
        "weight": weight,
        "path": path,
        "latency": latency,
        "nav": [round(v * 100) for v in result.daily.nav],
        "stages": [],
        "submitted": int(result.orders.quantity.sum()),
        "filled": int(result.orders.filled_quantity.sum()),
    }


def stages(key):
    capital, participation, weight, path, latency = key
    for i in range(5):
        yield (
            capital,
            participation if i else 100,
            weight,
            path,
            latency if i >= 2 else 0,
            5 if i >= 3 else 0,
            i == 4,
        )


def grid(workers):
    keys = list(
        itertools.product((5000, 10000, 40000), (10, 50), (0, 50, 100), PATHS, (0, 2))
    )
    # Reuse only identical complete inputs. Each distinct run has a fresh owner.
    unique = list(dict.fromkeys(stage for key in keys for stage in stages(key)))
    if workers == 1:
        results = list(map(replay, unique))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            results = list(pool.map(replay, unique, chunksize=4))
    lookup = dict(zip(unique, results, strict=True))
    rows = []
    for key in keys:
        runs = [lookup[k] for k in stages(key)]
        row = runs[-1].copy()
        row["stages"] = [r["nav"][-1] for r in runs]
        rows.append(row)
    return rows, len(unique)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, choices=(1, 2, 4), default=1)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    start = time.perf_counter()
    rows, count = grid(args.workers)
    payload = json.dumps(rows, separators=(",", ":"), allow_nan=False) + "\n"
    if args.output:
        with args.output.open("x") as f:
            f.write(payload)
    else:
        source = (
            Path(__file__).resolve().parents[2] / "apps/docs/src/data/decision-lab.json"
        )
        if source.read_text() != payload:
            raise ValueError("decision grid differs from engine output")
    print(
        json.dumps(
            {
                "workers": args.workers,
                "seconds": time.perf_counter() - start,
                "runs": count,
                "sha256": hashlib.sha256(payload.encode()).hexdigest(),
                "parent_peak_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "largest_child_peak_kib": resource.getrusage(
                    resource.RUSAGE_CHILDREN
                ).ru_maxrss,
            }
        )
    )


if __name__ == "__main__":
    main()
