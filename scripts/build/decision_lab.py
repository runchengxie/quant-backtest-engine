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
    capital, participation, weight, path, latency = key
    bars, targets = [], []
    for day, price in enumerate(PATHS[path]):
        start = pd.Timestamp("2026-01-05 09:30", tz="Asia/Shanghai") + pd.Timedelta(
            days=day
        )
        if day in (0, 2):
            targets.append(
                dict(
                    symbol="A",
                    decision_time=start,
                    entry_time=start + pd.Timedelta(minutes=1),
                    weight=0.5 if day == 0 else weight / 100,
                )
            )
        for minute in (0, 3, 6):
            volume = 300 if path == "thin" and day >= 2 else 1000
            bars.append(
                dict(
                    symbol="A",
                    time=start + pd.Timedelta(minutes=minute),
                    open=price,
                    high=price,
                    low=price,
                    close=price,
                    up_limit=15.0,
                    down_limit=price if path == "locked" and day >= 2 else 5.0,
                    volume=volume,
                    amount=volume * price,
                    tradable=True,
                )
            )
    frame, tape = pd.DataFrame(targets), pd.DataFrame(bars)
    stages = []
    # Ordered differences telescope even when a fee changes the affordable lot.
    for stage in range(5):
        fee = 5 if stage >= 3 else 0
        config = MinuteExecutionConfig(
            initial_cash=capital,
            participation_rate=participation / 100 if stage else 1,
            buy_fee_bp=fee,
            sell_fee_bp=fee,
            latency_minutes=latency if stage >= 2 else 0,
            lot_size=100,
            execution_minutes=10,
        )
        result = simulate_minute_execution(
            frame,
            tape,
            config,
            impact_model=LinearImpact(permanent=0.0001) if stage == 4 else None,
        )
        stages.append(round(result.daily.nav.iloc[-1] * 100))
    return dict(
        capital=capital,
        participation=participation,
        weight=weight,
        path=path,
        latency=latency,
        nav=[round(v * 100) for v in result.daily.nav],
        stages=stages,
        submitted=int(result.orders.quantity.sum()),
        filled=int(result.orders.filled_quantity.sum()),
    )


def grid(workers):
    keys = list(
        itertools.product((5000, 10000, 40000), (10, 50), (0, 50, 100), PATHS, (0, 2))
    )
    if workers == 1:
        return list(map(replay, keys))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(replay, keys, chunksize=4))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, choices=(1, 2, 4), default=1)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    start = time.perf_counter()
    rows = grid(args.workers)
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
            dict(
                workers=args.workers,
                seconds=time.perf_counter() - start,
                runs=len(rows) * 5,
                sha256=hashlib.sha256(payload.encode()).hexdigest(),
                parent_peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                largest_child_peak_kib=resource.getrusage(
                    resource.RUSAGE_CHILDREN
                ).ru_maxrss,
            )
        )
    )


if __name__ == "__main__":
    main()
