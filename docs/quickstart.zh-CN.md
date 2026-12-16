# 快速开始

[English](quickstart.md)

用一笔买卖核对现金和手续费。这里用的是美元账户，和仓库首页买入 5 股的人民币账户分开记账。

需要 Rust 1.99.0 或更新版本。上游固定为 NautilusTrader 0.66.0，Cargo.lock 固定传递依赖。
在 Linux 上打开仓库根目录，把下面的构建路径换成仓库外的目录。

```sh
export CARGO_TARGET_DIR=/path/to/your/data/engine-build
cargo build --locked
cargo run --locked -- capabilities
cargo run --locked -- run tests/fixtures/roundtrip.json
```

每笔成交按金额的 0.1%（10 个基点）收费。用合成行情跑完后，可以逐笔核对下面三行。

| 操作 | 现金变动（美元） | 现金余额（美元） |
| --- | --- | ---: |
| 开始 | 无 | 10000.00 |
| 每股 10 美元买 10 股 | 支付 100，另付 0.10 手续费 | 9899.90 |
| 每股 12 美元卖出 10 股 | 收到 120，扣除 0.12 手续费 | 10019.78 |

两笔手续费共 0.22 美元。股票已经卖完，所以期末净值和现金相同。上游撮合测试会核对这些数字。

`run` 读取一份 JSON 文件，标准输出只有一份结果 JSON。错误写入标准错误，退出码非零。
任务完成后，调用方需逐项检查订单状态，确认已成交与未完成数量。

Rust 调用方可以反序列化 `Request` 后调用同步的 `run(&request)`。
每次调用使用独立线程，避免上游在线程内保存的状态影响下一次调用。
这个线程仍使用当前进程的内存和权限。
需要超时、取消和内存限制时，由 runtime 启动独立 CLI 进程。

完整 Rust 调用示例见[英文页面](quickstart.md#library)。

[接着运行目标权重回测教程](tutorial.zh-CN.md)。
