"""Synthetic exit replay. Only the minute engine changes account balances."""

import argparse
import json
from pathlib import Path

import pandas as pd
from quant_backtest_core._minute.minute_execution import (
    MinuteExecutionConfig,
    simulate_minute_execution,
)
from quant_backtest_core.planning.sleeve_allocation import (
    SleeveDemand,
    allocate_external_fills,
    net_sleeve_demands,
)

VOLUME = {"normal": 5000, "half": 2500, "thin": 1000, "locked": 1000, "halt": 1000}
ACTIONS = ("sell", "reduce", "wait", "hold")
DAYS = pd.bdate_range(
    "2026-01-05 09:30", periods=6, normalize=False, tz="Asia/Shanghai"
)


def cents(value):
    return round(value * 100)


def audit(result, bars):
    tape = bars.set_index("time")
    orders = result.orders.set_index("order_id")
    fills = result.fills
    return {
        "timing": all(
            orders.loc[f.order_id].decision_time
            < orders.loc[f.order_id].entry_time
            < f.time
            for f in fills.itertuples()
        ),
        "capacity": all(
            q <= tape.loc[t].volume // 1000 * 100
            for t, q in fills.groupby("time").quantity.sum().items()
        ),
        "price": all(
            tape.loc[f.time].tradable
            and tape.loc[f.time].low <= f.price <= tape.loc[f.time].high
            and tape.loc[f.time].down_limit < f.price < tape.loc[f.time].up_limit
            for f in fills.itertuples()
        ),
        "balance": all(
            abs(d.nav - d.cash - d.positions_value) < 1e-7 and d.cash >= 0
            for d in result.daily.itertuples()
        ),
        "history": None,
    }


def simulate(path, action):
    bars, targets = [], []
    for day, start in enumerate(DAYS):
        price = (10, 9, 8.1, 8, 8.5, 9.5)[day]
        locked = path == "locked" and day in (1, 2)
        halted = path == "halt" and day in (1, 2)
        if halted:
            price = 10
        volume = 5000 if not day else (0 if halted else VOLUME[path])
        if not day or (action != "hold" and (day > 1 or action != "wait")):
            targets.append(
                {
                    "symbol": "A",
                    "decision_time": start,
                    "entry_time": start + pd.Timedelta(minutes=1),
                    "weight": 1
                    if not day
                    else (0.5 if day == 1 and action == "reduce" else 0),
                }
            )
        for minute in (0, 6, 9):
            bars.append(
                {
                    "symbol": "A",
                    "time": start + pd.Timedelta(minutes=minute),
                    "open": price,
                    "high": price,
                    "low": price,
                    "close": price,
                    "volume": volume,
                    "amount": price * volume,
                    "tradable": not halted,
                    "down_limit": price if locked else 5,
                    "up_limit": 15,
                }
            )
    tape = pd.DataFrame(bars)
    result = simulate_minute_execution(
        pd.DataFrame(targets),
        tape,
        MinuteExecutionConfig(
            initial_cash=10050,
            participation_rate=0.1,
            lot_size=100,
            execution_minutes=10,
            buy_fee_bp=5,
            sell_fee_bp=5,
        ),
    )
    return result, tape


def replay(path, action):
    result, tape = simulate(path, action)
    checks = audit(result, tape)
    if any(v is False for v in checks.values()):
        raise ValueError((path, action, checks))
    days = []
    shares = result.holdings.set_index("date").quantity
    for d in result.daily.itertuples():
        bars = tape[tape.time.dt.date == d.date]
        orders = result.orders[result.orders.entry_time.dt.date == d.date]
        fills = result.fills
        events = []
        for b in bars.itertuples():
            trades = fills[fills.time == b.time]
            events.append(
                {
                    "ts": str(b.time.value),
                    "price": cents(b.close),
                    "volume": b.volume,
                    "filled": int(trades.quantity.sum()),
                    "cost": cents(trades.transaction_cost.sum()),
                    "state": "halted"
                    if not b.tradable
                    else "limit"
                    if b.low == b.down_limit
                    else "open",
                }
            )
        days.append(
            {
                "events": events,
                "order": int(orders.quantity.sum()),
                "left": int(shares.get(d.date, 0)),
                "nav": cents(d.nav),
                "cash": cents(d.cash),
            }
        )
    if len(days) != 6 or days[0]["left"] != 1000:
        raise ValueError(days)
    return {"path": path, "action": action, "checks": checks, "days": days[1:]}


def split():
    demands = [
        SleeveDemand(
            name,
            "A",
            q,
            "2000",
            max(-q, 0),
            max(-q, 0),
            0,
            max_buy_price="9" if q > 0 else None,
            fee_budget="10",
            lot_size=100,
        )
        for name, q in zip("ABC", (-700, -500, 200), strict=True)
    ]
    plan = net_sleeve_demands(demands, reference_prices={"A": "9"})
    result, _ = simulate("thin", "sell")
    fills = [
        {
            "fill_id": str(i),
            "ts_ns": f.time.value,
            "symbol": f.symbol,
            "side": f.side,
            "quantity": f.quantity,
            "price": str(f.price),
            "gross_amount": str(f.gross_amount),
            "fee": str(round(f.transaction_cost, 2)),
        }
        for i, f in enumerate(result.fills.itertuples())
        if f.time.date() == DAYS[1].date()
    ]
    allocation = allocate_external_fills(plan, fills)
    # Compare with a hypothetical single execution of the same size and price.
    single = allocate_external_fills(
        plan, [dict(fills[-1], quantity=200, gross_amount="1800", fee="0.90")]
    )
    return [
        {
            "single": other.external_quantity,
            "name": d.sleeve,
            "request": r.quantity,
            "internal": d.internal_quantity,
            "market": d.external_quantity,
            "left": d.residual,
        }
        for d, r, other in zip(
            allocation.deltas, plan.demands, single.deltas, strict=True
        )
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    rows = [replay(p, a) for p in VOLUME for a in ACTIONS]
    # Negative controls: invalid evidence must never appear as a pass.
    result, tape = simulate("normal", "sell")
    result.fills.loc[0, "price"] = 99
    result.fills.loc[0, "quantity"] = 10000
    result.daily.loc[0, "cash"] = -1
    result.orders.loc[0, "decision_time"] = result.orders.loc[0, "entry_time"]
    if any(audit(result, tape).values()):
        raise ValueError("corrupt evidence accepted")
    payload = (
        json.dumps(
            {"rows": rows, "split": split()}, allow_nan=False, separators=(",", ":")
        )
        + "\n"
    )
    if args.output:
        with args.output.open("x") as f:
            f.write(payload)
    elif (
        Path(__file__).resolve().parents[2] / "apps/docs/src/data/exit-lab.json"
    ).read_text() != payload:
        raise ValueError("exit replay differs from engine output")


if __name__ == "__main__":
    main()
