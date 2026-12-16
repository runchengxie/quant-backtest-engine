# quant-backtest-engine

[简体中文](index.zh-CN.md)

Buy 10 shares at $10 each and sell them all at $12. The price move earns $20, but the account gains $19.78. The difference comes from two fees, $0.10 on the purchase and $0.12 on the sale.

Run this synthetic trade in the [quick start](quickstart.md) or [step through the replay](https://runchengxie.github.io/quant-backtest-engine/learn/flow/). The Rust `run` command uses market orders and the best bid and ask (L1). To see how many shares fill at each price level, use `depth` for an L2 order book.

The Rust adapter checks inputs and translates versioned requests and results. NautilusTrader matches orders, calculates fees and updates balances. Use [target sizing](sizing.md) to calculate order quantities. The [v2 session ledger](sessions.md) supports CNY and USD accounts with configurable T+1, buy lots and quote permissions. See the [Python backend limits](migration/corporate-action-conformance.md) for corporate actions and delistings.

[Backtesting explained](backtesting-explained.md) follows a forecast through fills, costs, portfolio choices and recovery in eight interactive synthetic scenes. Every numeric state remains readable without JavaScript.

## Start here

1. [Run the synthetic example](quickstart.md). Check for equity of 10019.78 and fees of 0.22.
2. [Read the contracts](contracts.md). Check the time, decimal and capability requirements.
3. [Understand the simulation](execution.md). Review timing, liquidity and valuation limits.
4. [Run durable jobs](runtime.md). Use opt-in v5 jobs with process limits and validated result publication.

## Names used in these docs

CLI means the command-line program. It reads a JSON request and writes a JSON result.
The Python SDK starts that same executable, validates the result and returns dictionaries.
The separate runtime handles job submission and state, starts engine processes,
applies resource limits and handles timeouts, cancellation and result storage. Local examples can call the CLI directly. quant-platform provides
portfolio construction and analytics, and retains Python backtests for unsupported workflows.

An L1 quote gives the best bid and ask with their displayed quantities, without a
full order book. NAV is cash plus marked position value. One basis point (bps) is
0.01%, so 10 bps is 0.1%. Configured T+1 prevents selling shares bought in the same
session until the next session. A contract specifies fields, types and validation
rules. JSON monetary values use decimal strings such as `"10000.00"` to preserve
precision. Timestamps are integer UTC nanoseconds since the Unix epoch and must
be preserved without rounding.

## Responsibilities

| Component | Owns |
| --- | --- |
| This engine | Stable request/result boundary, validation and upstream translation |
| NautilusTrader | Matching, execution events, fees and account balances |
| quant-platform | Portfolio construction, analytics and existing Python references |
| quant-backtest-runtime | Job state, isolated execution, cancellation and publication |

See [development](development.md) and [third-party notices](third-party-notices.md).

## Adoption status

Package 0.2.0, experimental. Upstream 0.66.0. Start with the
[weight-to-ledger walkthrough](tutorial.md), then review [capabilities and tested
consumer combinations](capabilities.md), [correctness evidence](correctness.md),
[measured batch costs](benchmarks.md) and [release instructions](releases.md).

[Learn backtesting step by step](https://runchengxie.github.io/quant-backtest-engine/learn/) · [Recorded event replay](https://runchengxie.github.io/quant-backtest-engine/lab/flow/).
