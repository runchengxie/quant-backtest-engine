# 交付验收与剩余工作

[English](acceptance.md)

新事件接口使用 `rust.nautilus.depth`，覆盖单证券多档盘口和账户反馈。输入、时钟与验收范围见[原生事件级深度回放](execution-fidelity.zh-CN.md#native-event-depth-profile)。原有会话命令沿用原行为。


先独立使用 Engine。合并后的 Python core 负责分钟与日频财务执行、恢复、有界规划及独立情景；
选股、训练和通用优化由调用方负责。双语教程与回放实验室也由本仓库交付。

## 当前验收范围（2026-12-28）

下表保留 11 月交付时的源码组合。当前 `packages/engine/Cargo.toml` 固定 `nautilus-backtest` 0.66.0。原生成交和账户由上游处理，本仓维护命令转换与 T+1 可卖约束。核对 `packages/engine/tests/sessions.rs` 中部分卖出撤单后的可卖量释放，以及同目录 `depth.rs` 中撤单到达前的成交。Python 日频卖出诊断和会话分支另见 `packages/core/tests/daily/test_sell_attempt_diagnostics.py` 与 `packages/core/tests/test_session_branching.py`。

下次改规则时，独立逐笔核对现金、费用、持仓和次日可卖量。调用方验收后再移除重复规则。兼容别名至少保留两个次版本周期，且须等所有受支持调用方完成迁移。下方历史安装回执不覆盖后续功能。

## 源码组合

下面分别记录源码身份，不能用同一个包版本号代替：

| 组件 | 已审查的合并源码 | 范围 |
| --- | --- | --- |
| Engine 财务提供方 C | `ad0895f1c2015eb31bd364b40741b0f7cd6e0048` | Core/SDK 0.3.0；独立日频实现与期间分段财务闭包 |
| Engine 教程 | `062a820de013d824686e6b5f6582843618929d27`（PR 26） | Astro 教程与回放实验室；保留八个场景、21 组预设 |
| Platform 消费者 C | `c211d36167acf7a81fd0c034beb14317e2036b7e`（PR 200） | 调用 Engine 的兼容适配；研究仍在 Engine 之外 |
| Runtime Engine v9 | `eb00e0b85459d64719d6dc05bc93a94a4ffbce95`（PR 60） | Runtime 0.2.0 固定 Engine 提供方；实际进程终止恢复已验收 |
| Runtime 保留基线 | `01ed4c34f955ef6cd39d13aa073b6d61b610d321` | 历史恢复保留完整原始版本及依赖环境 |

教程修订没有改变提供方的 `packages/core/`、`packages/python-sdk/`、Rust 源码或 Cargo 锁文件。
独立 wheel 验收记录实际构建提交和 SHA256，不给旧检查点重新命名。
按[安装说明](installation.zh-CN.md)，从同一个干净、经过审查的提交构建两个 wheel。
Core 支持 Python 3.12/3.13，独立 SDK 还支持 3.11；本次采用源码构建的 wheel，不要求发布到 PyPI。

## 2026-11-16 验收记录

从教程源码 `062a820` 新构建的 wheel，通过独立 SDK 3.11 和 Python 3.12/3.13
各八个核心可选依赖环境验收。完整核心测试每个解释器通过 957 项和三个子测试；
仅安装依赖的环境跳过 25 项 Rust/原生后端案例，另用真实后端分别通过全部 73 项
微观结构测试及两项 Rust 适配测试。最小日频环境各通过 319 项；SDK 对真实 Rust
可执行文件的 32 项测试通过。Rust 格式、clippy、测试与两个财务教程检查均通过。
线上基线的 228 个文件均与构建回执一致。这些测试范围有重叠，不能相加当作独立测试总数。

新构建 wheel 的 SHA256：

- Core：`57ed0dc2ede0bbc82dc6298965a5e56f05ffaba9308563f2509d5c2b50d89650`
- SDK：`bb5e3cd7322e2653729c17f856a1a1747f9b999275ce982a5374fd4e39ff616c`

## 复现财务检查

每个可选依赖组使用独立新环境，安装普通 wheel，从中立目录通过 `python -I -B` 执行。
`SOURCE` 是干净检出；`ENV`、`WHEELS`、`TASK_DATA` 是调用方选择的外部绝对路径。
数值依赖使用安装指南中的锁定基线。

| 检查 | 安装环境 | 验收内容 |
| --- | --- | --- |
| SDK/基础核心 | 仅 SDK / SDK + 无可选依赖的 core | `verify_installed_product.py --mode sdk` / `--mode base`；命名空间分离，不引入数值库或训练框架 |
| 分钟账户 | `[minute]` | `packages/core/examples/product/minute_session.py`：两笔成交、净流入 50 元，恢复后的完整账本和摘要与连续执行相同 |
| 独立情景 | `[scenario]` | `packages/core/examples/product/scenarios.py --output-root NEW_DIRECTORY`：无效案例单独失败；手算案例以 10 元买入 100 股，剩余现金为零 |
| 有界规划 | `[planning]` | `verify_installed_planning.py`：有限穷举得到 `(1, 1)`，支出 12，目标值 0.5 |
| 日频财务实现 | `[daily]` | `verify_installed_daily.py` 加 `packages/core/tests/daily`：实际安装归属、财务、公司行为、费用、估值及产品回归 |
| Python 订单簿 | `[microstructure]` | `verify_installed_microstructure.py --native absent`：实际撮合行为，以及缺失原生扩展时明确失败 |
| 全部可选依赖 | `[all]` | 运行安装后的完整 `packages/core/tests`；Rust 和原生扩展检查还需要真实可执行文件及扩展 |

上述 `verify_installed_*.py` 均位于 `SOURCE/tests/acceptance/`。
它们导入已安装的 wheel，不依赖可编辑源码安装。例如：

```sh
cd "$TASK_DATA"
"$ENV/bin/python" -I -B "$SOURCE/packages/core/examples/product/minute_session.py"
"$ENV/bin/python" -I -B "$SOURCE/tests/acceptance/verify_installed_daily.py"
"$ENV/bin/python" -I -B -m pytest "$SOURCE/packages/core/tests/daily" -q -p no:cacheprovider
```

分钟与日频命令应分别使用对应环境。既有 [Rust 目标权重教程](../tutorial.zh-CN.md)
验证下单数量、T+1 拒单、两笔成交、费用，以及逐日现金 + 持仓市值 = 净值；
最终净值 10197.8，佣金 2.2。较小的报价样例 `tests/fixtures/roundtrip.json`
则为最终净值 10019.78、佣金 0.22；两者是不同案例。

命令、退出码、Python 与依赖版本、源码版本、wheel/可执行文件哈希和生成结果保存在独立任务数据目录。
跳过 Rust 或原生扩展测试，不能算对应后端通过。日频现金、费用或估值证据不可用时仍须标记不可用；
不能补零，也不能只凭最终净值相同认定完整财务等价。

## 核对发布

既有 Documentation 工作流仍是唯一发布入口，构建两种页面、检查路由与旧锚点，运行真实构建页面的浏览器测试。
main 部署成功后，用预期的完整合并提交核验：

```sh
python -B "$SOURCE/tests/acceptance/verify/verify_deployed_site.py" \
  --url https://runchengxie.github.io/quant-backtest-engine/ \
  --revision "$MERGED_REVISION" --output "$TASK_DATA/deployed.json"
```

工具核对构建回执中每个线上文件的字节数与 SHA256，下载结束后再次核对回执。
版本过旧、文件变化或发布混杂都会失败。这是对浏览器和 CI 验收的补充，
不替代交互测试，也不能独立认证构建中财务结论的真实性。

## 2026-11-17 Runtime 接入验收

[Runtime PR 60](https://github.com/runchengxie/quant-backtest-runtime/pull/60)
已合并可选的 `engine.minute_session_resume` v9 提供方。确切合并版本通过实际进程终止恢复，
完整结果与原生账本字节相等。已审查实现的 25 项 v9 用例全部通过，覆盖四个中断边界；
当前目标分支检查及合并后 main CI 均通过。旧 v8 与 Rust 接入分别验证，
这些测试范围有重叠，不能相加当作独立测试总数。

复现 PR 60 时保留 Engine `ad0895f` 的原始源码环境或许可的 wheel。
[Runtime PR 61](https://github.com/runchengxie/quant-backtest-runtime/pull/61) 为独立队列改用 `292a67ae`。
[现行指南](https://runchengxie.github.io/quant-backtest-runtime/engine-financial-sessions.zh-CN/)对应新版本。
先核对所用 Runtime 发布版的 `internal/protocol/engine_financial.go` 和 `uv.lock`，不得给旧检查点换绑。
较新的 Engine 教程版本虽然具有相同的财务源码字节，但包版本号或不同 VCS 提交不能自动通过 Runtime 准入。
v9 使用独立任务库，不能让旧 worker 领取。生产服务启用与历史版本退役仍是独立操作。

## 剩余关卡

- 其他调用方版本继续保留各自确切的提供方与消费者验收回执。
  历史恢复仍需完整原始环境；v9 验收不授权热替换或删除兼容别名。
- 朋友的 5000 万元案例仍缺原始目标与下单意图、提交和到达时钟、初始现金/持仓/锁定、费用条款和可执行行情。
  既有固定成交诊断不能证明真实容量。
- 真实冲击与滑点校准需要可追溯数据和识别方案；合成敏感性分析不能证明因果冲击。
- 预测缓存、多起点诊断、跨证券冲击和通用非凸求解器需要单独定义问题及验收标准，
  不属于本次保持原算术口径的迁移前置条件。
- tick 采集、券商接入、生产启用、兼容别名移除和早期任务资源清理不在本次交付范围。

[执行机制与生产验收](execution-fidelity.zh-CN.md)

线上核验覆盖清单中全部公开文件。根目录中的空 `.nojekyll` 是 Pages 控制文件，单独记录在 `artifact_only_files`。此例外只接受空标记，其他文件缺失或哈希变化仍会报错。

## 算法后续盘点，2026-11-18

| 工作 | 当前实现 | 下一验收条件 |
| --- | --- | --- |
| 账户反馈与独立场景 | 财务模块已合并，账户独立，给定策略可根据反馈更新目标 | 每次发布保留调用方与提供方的精确安装包身份 |
| FIFO 与命令时序 | 独立的给定延迟回放，支持部分撤单、逐笔成交和独立回报时钟 | 注册版本化产品适配器，核对该后端的完整账户输出 |
| Nautilus L2 执行 | 独立版本化接口支持多档成交、命令延迟与实际账户反馈，保留回执和输入摘要 | 真实行情语义核验、历史排队校准与 Runtime 发布接入 |
| 历史队列与 5,000 万元容量 | 已有快照深度诊断和固定成交诊断 | 补齐原始目标与订单、初始账户、费用条款和可执行行情，明确报告无法比较的区间 |
| 冲击与滑点校准 | 已有给定系数的敏感性分析与执行成本证据接口 | 用自身订单与成交关联同期行情，验证识别方法与样本外分组结果 |
| 通用非凸优化 | 已有有限候选精确参考、有限联合执行搜索和保守现金约束的凸规划 | 按新求解器逐项定义目标、约束与独立参考解，再扩大最优性结论 |

网站按六项主要机制提供不同的演示入口。账户核对与选参、风险诊断保留为辅助主题。
首页动画解释概念数据流，各后端的可执行能力按对应接口验收。
[执行精度说明](execution-fidelity.zh-CN.md)记录新增命令回放接口及其边界。

## 合成算法验收 {#synthetic-assurance}

在装好 SDK、Core 和规划依赖的环境里运行
`scripts/verify/synthetic_assurance.py --engine "$ENGINE" --output "$TASK_DATA/assurance.json" --seed 7`。
输出使用新文件名，保留执行器哈希、源码版本、脚本与运行模块哈希，以及随机种子和每组假设。
其他种子使用各自的输出路径，共享数据别名保持原样。

验收把 Rust 整手规划与保留的 Fraction 枚举逐项比较，并独立列出库存问题的可行组合及经济结果。
冲击检查使用指数核二次成本作对照，核对同刻拆单和检查点恢复。
生成路径分别运行账户，检查种子、批次顺序、路径前缀与训练截止时间。
随机生成的原生目标持仓、买卖和撤单序列，还会经过 SDK 的逐成交账户核对。

反馈案例先观察实际买入的 4 股，撤掉余单，再规划补买 6 股，随后带着新指令从头重放同一前缀。
每次运行都由一个 Nautilus 账户记账。这个案例采用前缀重放，原生检查点恢复和任意优化回调仍需单独实现。

资金压力实验有 12 组，组合了 2000 万与 5000 万资金、三档深度和两种到达延迟。
每组记录成交与未成交数量、费用和相对参考价的差额。机会损失使用明确假设的期末价格 11。
这些案例核对给定条件下的机制。真实市场容量、历史排队位置、延迟分布与因果冲击仍需各自的证据。

历史分支 `feat/method-pages-20261108` 的 PR 19 已关闭，后续 PR 26 把教学内容整合到 Astro。
当前样例保留原有八个场景标识，文档也保留了来源版本 `4820af3`。
所有者于 2026 年 11 月 18 日确认退役。核对远端归档标签 `archive/method-pages-20261108` 指向完整提交 `4820af3b82940e7697cb8c92154315b1d59ee23d` 后，已移除历史分支与工作树。归档标签保留原始源码。
