# Quick start

[简体中文](quickstart.zh-CN.md)

Check cash and commissions on a round trip. This USD account is separate from the five-share CNY example in the repository README.

## Run

Requires Rust 1.99.0+. Upstream crates are pinned to 0.66.0 and Cargo.lock
pins transitive dependencies. Run these commands from the repository root on Linux, the first validated target. Replace the build path with a directory outside the checkout.

```sh
export CARGO_TARGET_DIR=/path/to/your/data/engine-build
cargo build --locked
cargo run --locked -- capabilities
cargo run --locked -- run tests/fixtures/roundtrip.json
```

`run` reads one JSON request file and writes one result JSON document to stdout.
Errors go to stderr with a nonzero exit code. The CLI never writes request files,
databases or result directories. A runtime can capture stdout and publish it under
its own durability and integrity rules. One request is executed per process.

The synthetic fixture charges 10 basis points (0.1%) on each fill. Check the cash balance after each trade.

| Action | Cash movement (USD) | Cash balance (USD) |
| --- | --- | ---: |
| Start | None | 10000.00 |
| Buy 10 shares at $10 | Pay 100 plus 0.10 commission | 9899.90 |
| Sell 10 shares at $12 | Receive 120 less 0.12 commission | 10019.78 |

Total commission is $0.22. With no shares left, final equity equals cash. Tests run the upstream engine and check these amounts. Check order status for unfilled quantities even when the command succeeds.

## Library

```rust,no_run
use quant_backtest_engine::{Request, run};
# fn main() -> anyhow::Result<()> {
let request: Request = serde_json::from_str(
    &std::fs::read_to_string("tests/fixtures/roundtrip.json")?
)?;
let result = run(&request)?;
println!("{}", result.equity);
# Ok(())
# }
```

The synchronous `run` function uses a fresh thread for upstream thread-local state
and disposes the engine after execution, including errors. Repeated calls are tested.
For timeout, memory limits and cancellation use isolated CLI processes supervised
by a runtime. The thread shares its process memory and permissions.

[Continue with the target-weight walkthrough](tutorial.md).
