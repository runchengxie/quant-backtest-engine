# 显式选择财务后端

[English](backends.md)

多时点因果策略与完整矩阵见[配对实验](experiments.zh-CN.md)。分钟后端的本地
`future_bar_fork` 能力见[受限分支](branching.zh-CN.md)：只允许修改未来行情值，
历史、事件时序、配置、金融事件带和策略初始身份必须保持一致；普通 restore 仍绑定精确输入。

新事件接口使用 `rust.nautilus.depth`，覆盖单证券多档盘口和账户反馈。输入、时钟与验收范围见[原生事件级深度回放](execution-fidelity.zh-CN.md#native-event-depth-profile)。原有会话命令沿用原行为。


Core 0.3.0 注册 `rust.nautilus.sessions`、`python.minute` 和 `python.daily`。
分钟输入、能力和可恢复接口见[财务恢复](recovery.zh-CN.md)。下文说明 Rust 后端。
它只调用一次现有 `EngineClient.run_sessions`。NautilusTrader 0.66.0
负责成交与会计，不增加 Python 现金账本，也不自动切换后端。
原生 CLI、SDK 身份、Rust 版本和原生 v1/v2 数据契约均保持不变。

初始产品范围为 `rust-session.v1`、CNY、原始股数、`Asia/Shanghai`，
单位必须恰为 `cash: CNY`。原生 USD 能力保持不变，但这个固定单位的产品配置不暴露 USD。
执行前拒绝策略、模型版本、情景变换、预测与风险输入、公司行动、恢复和检查点请求。
五项声明能力为 `session_ledger`、`configured_t_plus_one`、`buy_lots`、
`quote_trade_permissions`、`quote_liquidity`。安装 extra 不扩展 Rust 能力。

## 执行合成会话

从同一源码提交一起复制 `tests/fixtures/product/rust-session.json` 和
`synthetic-calendar.json`。日历必须是精确对象
`{"schema":"synthetic-calendar.v1","timezone":"Asia/Shanghai","sessions":[...]}`，
日期与请求中的有序会话日期一致。它只声明已提供的会话，不生成交易所日历，也不证明这些日期是交易日。

```sh
"$ENV/bin/quant-backtest" run-manifest "$INPUTS/rust-session.json" \
  --artifact-root "$INPUTS" --output-root "$OUTPUTS" \
  --rust-executable "$ENGINE" --rust-sha256 "$ENGINE_SHA256"
```

`$ENGINE` 是另行验证过的 Rust 可执行文件绝对路径，`$ENGINE_SHA256` 是其小写 SHA256。
二者是可信宿主参数，不来自请求。`packages/core/examples/product/rust_session.py` 接受同样的参数。
该 100 股 CNY 会话样例的最终现金和净值均为 `10197.8`，费用为 `2.2`。
独立的原生 quote-v1 样例仍为 `10000 -> 10019.78`，费用为 `0.22`。

Python 调用方式为 `run_manifest(manifest, context=BackendContext(artifact_root,
output_root, rust_executable, rust_sha256))`。后端接口包括 `descriptor()`、
`validate(manifest, context)`、`run(manifest, context)`。注册表由固定代码定义，
请求不能选择导入路径或可执行命令。

## 校验与工件

工件 URI 必须是可信输入根目录内的相对本地路径。网络地址、绝对路径、目录穿越和
逃出根目录的符号链接均被拒绝。解析前校验精确文件字节的 SHA256，拒绝重复 JSON 键和
非有限常量。加载工件中的品种与会话后，再执行 SDK 配置校验和原生 v2 语义预检。
字符串时钟直接转换为 Python 整数，不经过浮点数。Rust 在创建财务执行方前还会独立校验请求。

输出根目录也由可信宿主提供。结果 `<output_uri>` 和原生工件
`<output_uri>.native.json` 以独占方式新建，绝不覆盖已有文件或输入。
每次执行使用新的输出名称。可信调用方须确保执行期间根目录和符号链接保持稳定；
这里不提供针对恶意并发文件写入者的沙箱。
原生失败保留原始异常，不产生成功结果，也不触发后备执行。
持久化失败可能留下供排查的原生工件，不能把它当作已发布成功结果。
持久任务监督仍属于 Runtime。

## 证据与身份

| 产品表 | 原生来源 |
| --- | --- |
| fills | fills |
| positions | daily_positions |
| reports | orders（订单终态） |
| daily | daily_ledger |

其他注册表标为不可用。daily 表提供每日现金与净值观测，reports 表提供订单终态。现金流水、接纳事件与撤单事件需要独立证据。
费用保留在原生成交佣金和每日证据中，不再扣一次。归一化时钟为十进制整数字符串；
完整原生字段，包括拒绝记录和整数时钟，均保留在原始工件中。

原始工件保存 SDK 返回的完整已校验对象：UTF-8 JSON、键排序、紧凑分隔符和一个末尾换行。
`normalization.source_sha256` 对应上述规范序列化后实际落盘的字节。原始 stdout 的身份需按其自身字节确认。
`manifest_sha256` 使用同样的序列化规则计算请求编解码输出的摘要，原始输入 JSON 的字节摘要需另行保存。

提供方 distribution/version 标识已安装的 core 适配器，未知 Git 提交为 null。
`source_sha256` 按相对路径排序计算已安装 core 的 `.py` 文件：每个 UTF-8 路径加 NUL，
再加文件字节和 NUL。已验证 Rust 可执行文件摘要放在 `artifact_sha256`，绝不称为 Rust 源码摘要。
SDK 版本来自已安装包元数据。`required-*` 依赖键描述要求的原生契约和 Nautilus 0.66.0，
实际 Rust 包版本需通过独立构建证据核实。原生结果校验 Nautilus 身份，可执行文件摘要用于绑定该二进制工件。
不提供可执行文件时，能力查询中的 executable 身份为 null。
准确的发布与源码回执，以及后续 Runtime 的完整依赖闭包，仍需分别记录。

确定性订单簿撮合与回放已在提供方 B 源码实现，尚待合并发布。[订单簿 Python 与可选 PyO3 模式](../development/microstructure-rust.zh-CN.md).

## B 阶段能力矩阵

| 入口 | 支持范围 | 明确限制 |
| --- | --- | --- |
| `run_manifest`、`rust.nautilus.sessions` | 原生会话账本、配置的 T+1、买入整手和行情许可/容量 | 不支持场景、forecast/risk、Python 策略或检查点 |
| `run_manifest` / `open_session`、`python.minute` | 声明的分钟能力与精确恢复 | 原始入口拒绝 scenario/forecast/risk 转换 |
| `run_scenarios`、`scenario-minute-targets.v1` | 外部目标投影到各自独立的分钟所有者 | 单个可用性/决策切点、null risk、精确目标权重策略；回调受信任，可用性为合成声明 |
| 规划/费用/市场路径/微观结构叶子 API | 各自文档列明的范围 | 叶子能力并集不属于任一原始后端 |
| `python.daily` | 源码已实现，发布待完成 | `[daily]`；显式 CNY/上海目标、日历和单位；不支持恢复 |

见[场景合同与精确收据](scenarios.zh-CN.md)，包括声明谱系和隐藏状态限制。
Core 0.3.0 的发布身份需同时核对已合并源码与实际产物回执。

[日频输入契约](daily-inputs.zh-CN.md)与[完整输出](../reference/outputs/backtest-outputs.zh-CN.md)说明理想、容量、调整及序列执行的边界。容量诊断支持流动性/参与率与交易许可、执行窗口及连续零成交中止；拒绝涨跌停、上市状态、T+1 和买卖整手约束。该模式没有股数/现金/费用账本；期间诊断是独立 Python API，不属于可执行后端能力。

调整和顺序模式的中立请求在执行前拒绝 `enforce_listing_status=True`。旧买入路径未实现该约束；直接调用旧 API 的行为保持不变。

复权单位的显式停牌估值是现有账本上的可选策略，要求独立布尔停牌列和交易日年龄上限；不会补充可执行报价，也不扩大原始股数或公司行动支持范围。参见[策略及端点证据](daily-inputs.zh-CN.md#explicit-suspension-valuation)。
