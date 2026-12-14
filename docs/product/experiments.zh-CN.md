# 配对多路径实验

[English](experiments.md)

使用 `build_experiment` 和 `run_experiment`，让不同策略面对相同的、已满足执行契约的
行情路径与执行条件。完整保留“市场路径 × 执行条件 × 策略”矩阵，包括失败尝试。
`analyze_experiment` 输出配对差值和执行条件与策略的交互差值，不把合成路径当作独立市场样本。

```python
from quant_backtest_core.scenarios import (
    ExecutionCondition, PolicyVariant, build_experiment, run_experiment,
    analyze_experiment, load_experiment,
)

plan = build_experiment(
    markets,  # {行情语义标识: ScenarioCase}，采用 recomputed 分钟场景
    [ExecutionCondition("normal", {}),
     ExecutionCondition("thin", {"config": {"participation_rate": "0.1"}})],
    [PolicyVariant("control", control_policy_ref),
     PolicyVariant("candidate", candidate_policy_ref)],
    seed=17, experiment_id="declared-synthetic-study",
)
run = run_experiment(plan, context=context, policy_factories=factories)
report = analyze_experiment(run, baseline_policy="control", baseline_execution="normal")
same_report = analyze_experiment(load_experiment(context.output_root),
                                baseline_policy="control", baseline_execution="normal")
assert same_report == report
```

安装 core 的 `[scenario]` extra 后，可用新目录运行已安装包的合成示例：

```sh
python -I -B packages/core/examples/product/path_experiments.py --output-root "$DATA_ROOT/path-experiment-example"
```

示例采用两条已提供的流动性路径、两种成交参与率和两个策略，共八个独立财务所有者。
初始现金 `1000` 元、价格 `10` 元，费用和冲击为零，成交量可手工核对。
策略配对成交金额差值的均值为 `775`，低参与率减正常参与率的差值均值为 `-225`，
策略与执行条件的双重差分均值为 `-450`。这些数值只描述该合成案例，不代表市场表现或投资建议。

## 身份与状态隔离

`ExecutionCondition(key, settings)` 只接受分钟 `config`、`impact` 和
`report_delay_seconds` 覆盖值。Config 合并到已有配置，其余字段替换声明值。
SDK 与财务所有者继续拒绝不支持的参数。初始账户、币种、金融事件带和决策时间不属于执行条件覆盖范围。
`PolicyVariant(key, PolicyRef)` 沿用[因果场景](scenarios.zh-CN.md)的空配置本地策略契约。

每个维度使用唯一的语义标识。单元按行情、执行、策略标识排序，调整输入顺序不会改变身份。
计划绑定完整 manifest、原始产物哈希及全部单元身份；新增无关单元不会移动已有单元的随机抽样键。
行情的 base/transformation 哈希仍由调用方声明，矩阵不会证明其生成过程正确。

工厂按策略标识注册，每次收到不可变的 `TrialContext`，含场景身份、三个维度标识及三个
`RandomStream`。工厂必须返回新的策略实例。现有因果执行器检查直接实例复用，并继续使用原有
分钟财务所有者和订单、报告门控。共享可变子对象与隐藏依赖仍由调用方负责。

## 共同随机数

| 随机流 | 命名空间维度 | 对照含义 |
| --- | --- | --- |
| 市场 | 实验、行情标识 | 执行条件和策略之间共享 |
| 执行 | 实验、行情标识、执行条件标识 | 策略之间共享 |
| 策略 | 实验、三个维度标识 | 策略独立维护状态 |

`RandomStream(seed, namespace).uniform(*event_key)` 和 `.normal(*event_key)`
均无抽样游标。应按显式事件身份、标的、UTC 时钟和用途取数，不依赖调用先后或全局 RNG。
事件键接受字符串和整数，两种类型不同；均匀分布不含端点。
`.derived_seed` 提供非负 63 位种子，供调用方显式初始化外部生成器。
若要求正态抽样浮点值完全一致，还需固定运行环境。

工厂会收到这些随机流，当前确定性的分钟撮合器不会自动把它们变成随机成交。
调用方必须在生成器、策略或模型中显式使用；随机流身份本身不能证明实际使用情况。
比较策略时复用已经生成的行情输入，若为每个策略分别重抽行情，就破坏了配对条件。

## 统计与缺失证据

指标包括期末 NAV、总收益率、**日频**最大回撤、成交金额、成交费用、已提交订单的未成交数量，
以及成交总金额除以初始现金的换手指标。有限小数金额的加减保留有效位，比例至少使用 50 位
Decimal 精度。多个母订单可能重复表达同一投资组合需求，未成交数量之和不等于经济机会成本。

外部出入金存在时，使用所有者提供的累计收益率；若事件表不可用，或存在出入金但缺少所有者调整值，
不会只凭 NAV 推算投资收益。日频回撤包含初始账户锚点，必要时使用资金流调整后的累计收益；
它不衡量日内回撤。未知估值不会补零。

报告保留绝对结果分组、全部尝试、失败率、策略配对差值、执行条件配对差值和双重差分。
每项对照同时列出应有配对数、完成配对数、失败排除数、有效指标数、缺失排除数及不同市场路径数。
某个单元失败不会把成功的对照单元从实验记录中抹去。共享同一行情的多个执行单元不会增加独立市场
样本数。分位数采用线性插值（type 7），只描述所提供场景；不据此推算 IID 标准误、置信区间或校准概率。

## 保存与边界

输出根目录必须是新目录，并与源产物分离。调用工厂前，`experiment-plan.json` 记录全部获准执行的
单元；各场景独立保存组合回执与所有者结果；`experiment-result.json` 保留全部正常返回的尝试。
取消会在写入中断证据后向上传播，计划和已完成场景的回执仍保留，不为未启动单元编造结果。
持久化任务准入、重试、并行调度和恢复仍归 Runtime 管理。

`load_experiment` 在离线分析前检查计划内容身份、随机流身份、结果类型、场景回执哈希及顺序覆盖。
这些文件应一起保留。摘要可以发现意外修改，不能证明恶意重写后的证据真实。
复现时仍须保留原始字节、代码、依赖与源码修订。本层不拟合研究模型，也不校准生成器概率。
解释合成尾部结果前，应结合[路径诊断](../backtest/market-paths.zh-CN.md)和另外经过验证的市场证据。
复用共同历史请参阅[受限 checkpoint 分支](branching.zh-CN.md)。

## 复现资金与成交实验

用安装了分钟执行依赖的环境运行以下命令。每次将 900 个阶段请求去重，完成 585 次四日单股模拟，核对网页上的 180 组结果。每组按参与率、延迟、费用和冲击的顺序逐次重跑。期末资产先四舍五入到分，再逐步相减。基准仍受整手和涨跌停约束。成交率以累计提交股数为分母，重复下单重复计入。样例没有赋予路径概率，不能据此估算真实策略容量。耗时不含解释器启动和导入，Linux 内存数字分别是主进程和最大子进程的峰值，不能相加当作并发峰值。

最后一条命令用合成样本选择同价排队股数和永久冲击系数，再用留出的样本验证。真实校准还需要带时间顺序的逐笔委托、撤单、成交回报和可比的价格基准。

```sh
python scripts/build/decision_lab.py --workers 1
python scripts/build/decision_lab.py --workers 2
python scripts/verify/decision_calibration.py
```

## 五天清仓回放

运行 `python scripts/build/exit_lab.py`，用 20 次独立分钟模拟核对双语页面。每次用 10,050 元本金按每股 10 元买入 1,000 股。随后五天每天观察北京时间 09:30、09:36 和 09:39 三个时点，09:31 下单。每段最多参与成交量的 10%，向下取整到 100 股，双向费率万分之五。首日把目标仓位降到一半会委托卖出 500 股。其他方案是立即全卖、晚一天卖或一直持有。未完成的清仓每天重试。样例没有模拟止损和盘中排队。

缩量八成时，每个可交易时段只能卖一手。前两天停牌或跌停，第五天结束还剩 400 股。停牌沿用上次收盘价。只有每天的股数和精确到分的账户总值都相同才归入同组。脚本检查成交时间顺序、成交量上限、价格限制和每日账户加总，也会故意改坏记录来验证检查能否发现错误。历史数据当时是否可得、策略在新样本上是否稳定，仍须在独立研究中验证。

共享账户的例子先抵消反向需求，再按剩余需求比例分配两笔各 100 股的成交。和假设一次成交 200 股的结果比较，可以看出逐笔取整会改变各策略分到的股数。
