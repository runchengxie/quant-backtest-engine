"""Descriptive paired sensitivity analysis of owner-reported financial results."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal, localcontext
from typing import Any

from quant_backtest_engine.product import ProductResult

from .experiments import ExperimentRun

METRICS = (
    "terminal_nav",
    "total_return",
    "daily_max_drawdown",
    "filled_notional",
    "transaction_cost",
    "unfilled_submitted_quantity",
    "gross_turnover_on_initial_cash",
)


def _number(value: Any) -> Decimal | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("financial analysis requires decimal strings or null")
    number = Decimal(value)
    if not number.is_finite():
        raise ValueError("financial analysis requires finite reported values")
    return number


def _text(value: Decimal | None) -> str | None:
    if value is None:
        return None
    if not value:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _precision(values: Sequence[Decimal]) -> int:
    """Enough precision for exact finite sums/differences, plus ratio headroom."""
    if not values:
        return 50
    low = min(int(v.as_tuple().exponent) for v in values)
    high = max(v.adjusted() for v in values)
    return max(50, high - low + len(str(len(values))) + 4)


def _sum(values: Iterable[Decimal]) -> Decimal:
    numbers = list(values)
    with localcontext() as context:
        context.prec = _precision(numbers)
        return sum(numbers, Decimal(0))


def _difference(values: Sequence[Decimal], signs: Sequence[int]) -> Decimal:
    return _sum(
        value if sign == 1 else value.copy_negate()
        for value, sign in zip(values, signs, strict=True)
    )


def result_metrics(result: ProductResult, *, initial_cash: str) -> dict[str, str | None]:
    """Daily drawdown uses owner flow-adjusted returns when external flows exist.

    Empty available fills/orders mean zero activity; missing tables/values remain
    unknown. Unfilled quantities sum submitted parent orders, not unique demand.
    """
    if result.provider.backend_id != "python.minute":
        raise ValueError("experiment metrics currently support the minute owner only")
    initial = _number(initial_cash)
    if initial is None or initial < 0:
        raise ValueError("nonnegative initial_cash is required")
    tables = {table.name: table for table in result.tables}

    def rows(name: str) -> tuple[Mapping[str, Any], ...] | None:
        table = tables.get(name)
        return table.rows if table is not None and table.status == "available" else None

    daily, flows, fills, orders = (
        rows("daily"),
        rows("capital_flows"),
        rows("fills"),
        rows("reports"),
    )
    result_values: dict[str, Decimal | None] = dict.fromkeys(METRICS)
    with localcontext() as context:
        context.prec = 50
        if daily:
            nav = [_number(row.get("nav")) for row in daily]
            result_values["terminal_nav"] = nav[-1]
            adjusted = [_number(row.get("cumulative_return")) for row in daily]
            if adjusted[-1] is not None:
                result_values["total_return"] = adjusted[-1]
            elif flows == () and nav[-1] is not None and initial > 0:
                result_values["total_return"] = nav[-1] / initial - 1
            equity: list[Decimal] | None = None
            if all(value is not None for value in adjusted):
                equity = [Decimal(1), *(1 + value for value in adjusted if value is not None)]
            elif flows == () and initial > 0 and all(value is not None for value in nav):
                equity = [initial, *(value for value in nav if value is not None)]
            if equity is not None:
                peak, drawdown = equity[0], Decimal(0)
                for value in equity[1:]:
                    peak = max(peak, value)
                    drawdown = max(drawdown, 1 - value / peak)
                result_values["daily_max_drawdown"] = drawdown
        if fills is not None:
            notional = [_number(row.get("gross_amount")) for row in fills]
            fees = [_number(row.get("transaction_cost")) for row in fills]
            if all(value is not None for value in notional):
                gross = _sum(value.copy_abs() for value in notional if value is not None)
                result_values["filled_notional"] = gross
                if initial > 0:
                    result_values["gross_turnover_on_initial_cash"] = gross / initial
            if all(value is not None for value in fees):
                result_values["transaction_cost"] = _sum(
                    value for value in fees if value is not None
                )
        if orders is not None:
            if len({row.get("order_id") for row in orders}) != len(orders):
                raise ValueError("minute order summaries require unique parent order IDs")
            remaining: list[Decimal] = []
            for row in orders:
                quantity, filled = _number(row.get("quantity")), _number(row.get("filled_quantity"))
                if quantity is None or filled is None:
                    break
                if not 0 <= filled <= quantity:
                    raise ValueError("reported filled quantity exceeds parent order quantity")
                remaining.append(_difference([quantity, filled], [1, -1]))
            else:
                result_values["unfilled_submitted_quantity"] = _sum(remaining)
        # Formatting inside this context avoids default-context rounding of ratios.
        return {name: _text(value) for name, value in result_values.items()}


def _distribution(values: list[Decimal]) -> dict[str, Any]:
    if not values:
        return {
            "n": 0,
            "mean": None,
            "min": None,
            "max": None,
            "p05": None,
            "median": None,
            "p95": None,
        }
    ordered = sorted(values)
    with localcontext() as context:
        context.prec = _precision(ordered)

        def quantile(q: str) -> str | None:
            position = Decimal(q) * (len(ordered) - 1)
            low = int(position)
            value = ordered[low]
            if low + 1 < len(ordered):
                value += (ordered[low + 1] - value) * (position - low)
            return _text(value)

        return {
            "n": len(values),
            "mean": _text(_sum(values) / len(values)),
            "min": _text(ordered[0]),
            "max": _text(ordered[-1]),
            "p05": quantile("0.05"),
            "median": quantile("0.5"),
            "p95": quantile("0.95"),
        }


def analyze_experiment(
    run: ExperimentRun,
    *,
    baseline_policy: str,
    baseline_execution: str | None = None,
    metrics: Sequence[str] = METRICS,
) -> dict[str, Any]:
    """Pair on matching market/execution/policy axes; never assume IID paths."""
    requested = tuple(metrics)
    if not requested or len(set(requested)) != len(requested) or set(requested) - set(METRICS):
        raise ValueError("unknown, duplicate or empty experiment metric selection")
    policies = sorted({c.policy_key for c in run.plan.cells})
    executions = sorted({c.execution_key for c in run.plan.cells})
    markets = sorted({c.market_key for c in run.plan.cells})
    if (
        baseline_policy not in policies
        or baseline_execution is not None
        and baseline_execution not in executions
    ):
        raise ValueError("comparison baseline must be a planned axis key")
    cells = {
        (c.market_key, c.execution_key, c.policy_key): (c, a)
        for c, a in zip(run.plan.cells, run.attempts, strict=True)
    }
    observations: dict[str, dict[str, str | None]] = {}
    for cell, attempt in zip(run.plan.cells, run.attempts, strict=True):
        observations[cell.cell_id] = (
            result_metrics(
                attempt.result, initial_cash=str(cell.case.manifest.initial_account["cash"])
            )
            if attempt.status == "completed" and attempt.result is not None
            else dict.fromkeys(METRICS)
        )

    def contrast(
        groups: list[tuple[tuple[str, str, str], ...]], signs: list[int], **labels: str
    ) -> dict[str, Any]:
        paired = 0
        excluded = 0
        used_markets: set[str] = set()
        differences: dict[str, list[Decimal]] = {name: [] for name in requested}
        records = []
        for keys in groups:
            members = [cells[key] for key in keys]
            failed = any(attempt.status != "completed" for _, attempt in members)
            record: dict[str, Any] = {
                "market_key": keys[0][0],
                "cells": [c.cell_id for c, _ in members],
                "status": "excluded-failed" if failed else "paired",
                "differences": {},
            }
            if failed:
                excluded += 1
            else:
                paired += 1
                used_markets.add(keys[0][0])
                for name in requested:
                    values = [_number(observations[c.cell_id][name]) for c, _ in members]
                    value = (
                        None
                        if any(v is None for v in values)
                        else _difference([v for v in values if v is not None], signs)
                    )
                    record["differences"][name] = _text(value)
                    if value is not None:
                        differences[name].append(value)
            records.append(record)
        return {
            **labels,
            "eligible_pairs": len(groups),
            "paired": paired,
            "excluded_failed": excluded,
            "market_count": len(used_markets),
            "eligible_market_count": len({keys[0][0] for keys in groups}),
            "metrics": {
                name: {**_distribution(values), "excluded_missing": paired - len(values)}
                for name, values in differences.items()
            },
            "pairs": records,
        }

    policy_comparisons = [
        contrast(
            [((m, e, p), (m, e, baseline_policy)) for m in markets for e in executions],
            [1, -1],
            baseline=baseline_policy,
            candidate=p,
        )
        for p in policies
        if p != baseline_policy
    ]
    execution_comparisons = (
        []
        if baseline_execution is None
        else [
            contrast(
                [((m, e, p), (m, baseline_execution, p)) for m in markets for p in policies],
                [1, -1],
                baseline=baseline_execution,
                candidate=e,
            )
            for e in executions
            if e != baseline_execution
        ]
    )
    interactions = (
        []
        if baseline_execution is None
        else [
            contrast(
                [
                    (
                        (m, e, p),
                        (m, e, baseline_policy),
                        (m, baseline_execution, p),
                        (m, baseline_execution, baseline_policy),
                    )
                    for m in markets
                ],
                [1, -1, -1, 1],
                policy=p,
                execution=e,
                baseline_policy=baseline_policy,
                baseline_execution=baseline_execution,
            )
            for p in policies
            if p != baseline_policy
            for e in executions
            if e != baseline_execution
        ]
    )
    completed = sum(a.status == "completed" for a in run.attempts)
    absolute_groups = []
    for policy in policies:
        for execution in executions:
            selected = [cells[(market, execution, policy)] for market in markets]
            valid = [cell for cell, attempt in selected if attempt.status == "completed"]
            statistics = {}
            for name in requested:
                values = [_number(observations[cell.cell_id][name]) for cell in valid]
                known = [value for value in values if value is not None]
                statistics[name] = {
                    **_distribution(known),
                    "excluded_missing": len(valid) - len(known),
                }
            absolute_groups.append(
                {
                    "policy_key": policy,
                    "execution_key": execution,
                    "attempted": len(selected),
                    "completed": len(valid),
                    "failed": len(selected) - len(valid),
                    "metrics": statistics,
                }
            )
    with localcontext() as context:
        context.prec = 50
        failure_rate = _text(Decimal(len(run.attempts) - completed) / len(run.attempts))
    return {
        "schema": "scenario-paired-analysis.v1",
        "plan_id": run.plan.plan_id,
        "attempted": len(run.attempts),
        "completed": completed,
        "failed": len(run.attempts) - completed,
        "failure_rate": failure_rate,
        "absolute_groups": absolute_groups,
        "inference": "descriptive paired sensitivities; execution cells are not independent market samples; no IID confidence or calibrated probability claim",
        "quantiles": "linear interpolation (type 7); descriptive only",
        "drawdown_frequency": "daily owner observations, including initial account anchor",
        "ratio_precision": "at least 50 decimal digits; finite monetary sums/differences exact",
        "unfilled_scope": "sum of unfilled submitted parent-order quantities; not unique demand or opportunity cost",
        "observations": observations,
        "policy_comparisons": policy_comparisons,
        "execution_comparisons": execution_comparisons,
        "interactions": interactions,
    }
