# 独立场景执行

[English](scenarios.md)

行情、执行条件与策略的完整矩阵、共享随机流及失败感知统计，见[配对实验](experiments.zh-CN.md)。
分步运行与受限未来行情分支，见[checkpoint 分支](branching.zh-CN.md)。

## 多决策时点的独立路径

每条路径需要根据实际账户反馈持续重算决策时，使用 `run_session_scenarios`。
原有 `run_scenarios` 仍保留单次预测切点契约。两个入口都复用现有分钟财务所有者。

```python
from quant_backtest_core.scenarios import MarketPolicy, MarketView, run_session_scenarios

# make_policy(identity: ScenarioIdentity) -> MarketPolicy
attempts = run_session_scenarios(cases, context=context, policy_factory=make_policy)
```

工厂只收到场景身份，每次必须返回新的策略实例。`MarketPolicy` 与本地 Session
策略一样声明 `policy_id`、`version`、`state_schema`，实现 `state()`、
`restore_state(state)`，但决策方法为
`decide(observation, market) -> Mapping[str, str]`。
策略身份必须匹配 manifest 中显式、空配置的 policy 引用。
在工厂中初始化策略状态和随机流；seed 仍是调用方管理的来源标识。
重复返回同一实例会使后一个场景失败，包括前一个场景已经失败的情况。
工厂还须避免共享可变子对象；实例身份检查无法发现这类共享或外部全局变量。
建议为每个场景单独创建并设定随机生成器的种子。

分钟 targets 只声明决策、入场时间和标的范围，weight 必须是零占位值。
每个决策时点重新计算的权重会替代占位值。首版要求每行显式声明
`information_time == decision_time`，同一决策时点只能对应一个入场时点；
同一决策和入场时点可以有多个标的。滞后的信息切点、非零占位权重、fixed 模式、
forecast/risk 产物、非分钟后端以及非空策略配置都会被明确拒绝。
原有分钟时序、账户、日历和执行约束继续生效。

`market` 是不可变的 `MarketView(as_of_ns, bars)`，只含
`time <= as_of_ns` 的完整行情行，按 UTC 收盘时点和标的排序，包含恰好在切点收盘的行。
这里采用声明的 `synthetic-bar-close-convention.v1`，不代表真实供应商的数据到达时间。
金额和时钟仍为字符串。策略不会通过此接口收到未来 manifest、日历、事件带或源文件引用，
`observation.account` 也不含 `proposed_weights`；观察和行情行均递归不可变。
账户估值沿用分钟所有者的事件顺序，其标记价可能早于决策时刻收盘的 bar；行情视图则包含
该根已经收盘的 bar。没有新增估值或现金账本。

`observation` 包含该路径已经送达的账户状态和待处理报告。部分成交、费用、冲击、
公司行为和报告延迟因此会影响后续决策。原有未完成订单和报告门控继续生效：
阻塞时仍可能调用策略，但其返回权重无法绕过门控；门控前仍按所有者规则检查权重范围与组合权重总和。
策略状态会随调用推进，因此应检查 reports。

所有场景输入均在调用工厂前完成快照。保留原始产物字节，并在执行前后检查可观察到的修改。
每次尝试有独立输出目录、财务所有者和 `scenario-session-composition.v1` 回执。
回执保留原始和执行 manifest 及哈希、来源快照、可检查时的策略源码、初始状态、
各次决策的行情哈希、行数、账户观察、返回权重及其哈希、策略状态哈希和门控是否阻塞。
执行 manifest 只保留零权重时间表，实际决策记录在回执和所有者结果中。
所有者结果中的产物引用相对于该场景的 `execution/` 目录；回执和保存的 checkpoint
引用相对于外层输出根目录。失败路径保留原始错误和最后一次成功的 checkpoint；
普通错误不会阻止后续路径，取消操作则直接向上传播。

重跑时使用新的输出根目录，不覆盖已有证据。Checkpoint 绑定精确的 Session 输入和策略。
其中嵌套的 `scenario-market-policy-state.v1` 状态绑定捕获的实际策略类型、源码身份及其状态，
不只绑定适配器实现；
此接口不支持将其恢复到修改后的未来行情，也未实现反事实分支。
工厂与策略仍是受信任的本地代码：接口截断和不可变性不构成沙箱，也无法证明代码没有隐藏的
前视依赖。合成路径是依赖生成假设的敏感性实验，不是独立、经过校准的市场样本。

Core 0.2.0 可将受信任的本地回调输出转为 `python.minute` 实际使用的目标仓位。
请显式安装 `[scenario]`。B 阶段源码与 wheel 仍须完成整体审查和合并后，消费者才能切换；
发布身份需同时核对已合并源码与实际产物。

```sh
python -I -B packages/core/examples/product/scenarios.py --output-root "$DATA_ROOT/scenario-example"
```

输出目录必须尚不存在。示例依次执行 A、不支持的中间案例、B 和固定目标 B 对照。
每个账户独立持有现金 `1000`，原始目标均为 `0`。早期合成收盘价 `9`、`11` 使外部回调
分别返回目标 `0`、`1`。决策标记价与后续成交价均为 `10`：B 买入 `100` 股，现金归零；
A 与固定目标 B 不买入。中间案例在调用财务所有者前失败，后续 B 仍执行。
09:33 的行情区间从 09:32:30 开始，严格晚于 09:31 入场加一分钟延迟。
成交量 `1000`、参与率 `1`、整手大小 `1`，交易许可、涨跌停和日历均明确，费用、税和冲击为零。
此例可用手算核对合成执行结果，市场适用性需用独立数据验证。

## API 与能力边界

```python
from quant_backtest_core.scenarios import (
    ScenarioCase, PredictionArtifacts, PredictionProvider, ScenarioAttempt, run_scenarios,
)
# ScenarioCase(identity: ScenarioIdentity, manifest: ProductManifest)
# provider.recompute(case, inputs) -> PredictionArtifacts
# PredictionArtifacts(forecast, risk, policy, provider_id, provider_version,
#                     available_ns, input_sha256)
# run_scenarios(cases, *, context, prediction_provider=None) -> tuple[ScenarioAttempt, ...]
# ScenarioAttempt(identity, status, result, failure, *, composition=None)
```

固定组合注册表仅支持 `python.minute` 与 `scenario-minute-targets.v1`。
`risk` 必须为 null。回调返回 null policy 时保留请求策略；非空策略必须精确等于
`{"id":"target-weights","version":"v1","state_schema":"target-weights-state.v1","config":{}}`。
请求不能加载任意导入路径、命令、估计器、风险模型或优化器。受影响的特征、预测和决策由回调负责，
Engine 只校验并投影可直接执行的目标行，交给原有财务所有者。原始 minute 与 Rust 入口仍拒绝
scenario/forecast/risk 转换。

`forecast_mode` 必须显式为 `recomputed` 或 `fixed`；family 仅接受
`external-market-path`、`execution-perturbation`，这些类别记录调用方对情景的解释，转换算法需独立验证。
重算模式必须提供受信任回调。固定模式保留请求目标，forecast 可为 null，也可为目标行与请求
精确一致的同类型产物；固定模式不会调用回调。不支持的原始或返回产物、策略、风险和后端均失败。

同一个回调对象服务整个序列，应按案例保持确定性，或自行按案例标识隔离内部状态；每个案例的策略隔离需由调用方显式保证。
每次原始运行创建全新的账户、策略桥、目标策略和配置的冲击实例。顺序不应形成财务状态依赖。
seed 是谱系标识，不会让确定性的 minute 所有者自动随机化。

## 精确输入域

JSON 规范哈希采用 SHA256：UTF-8、键排序、紧凑 `,`/`:` 分隔、不转义 Unicode、仅有限数字，
末尾恰好一个 LF。ArtifactRef 哈希覆盖原文件的精确字节，包括空白。重复键和非有限常量均被拒绝。
金额与 UTC 纳秒时钟始终以字符串传输，时钟不经过浮点转换。

回调 `inputs` 精确包含以下字段：

| 字段 | 含义 |
| --- | --- |
| `schema` | `scenario-inputs.v1` |
| `scenario` | 精确 SDK ScenarioIdentity 对象 |
| `prediction_request_sha256` | `resolved_manifest` 的规范哈希 |
| `resolved_manifest` | 下述严格 SDK 预测输入视图 |
| `calendar` | 解析后的精确合成日历 JSON |
| `sources` | 日历、输入文件和事件带文件的来源描述 |

每条来源描述精确包含 `pointer`、`reference`、`snapshot`、`sha256`。
指针指向原 manifest 字段 `/calendar`、`/inputs/<name>` 或 `/tapes/<name>`。
两种 ref 均为 `{uri,sha256,media_type}`；快照 URI 为案例来源目录内的
`artifacts/<sha256>.json`，哈希覆盖保留的原始字节。内联值由整个 envelope 哈希绑定。

预测视图补入案例标识，将输入文件和事件带解析为内联 JSON，保留其他声明，并把日历引用改为
内容字节相同的快照引用。只将 `forecast` 置 null，避免输出证据参与自己的输入哈希。
forecast 来源描述以及间接包含该引用的完整请求哈希也不进入此哈希域。
`risk` 本来就必须为 null；scenario、policy、账户、行情、事件带、设置、单位、时钟和必需能力仍被绑定。

传给回调的独立 ScenarioCase，其 manifest 与 `inputs.resolved_manifest` 完全相同。
收据另行保留完整原请求、补入标识后的请求及各自哈希，包括原 forecast 引用与快照字节。
只改变 forecast 的 URI/哈希会改变完整请求身份，不改变预测视图哈希；非 forecast 输入变化会改变输入哈希。
因此可先按视图制作固定目标产物，再附上引用，而无需自引用哈希。回调输入为独立副本，调用后再次比较；
发现输入修改或产物字节变化时，在财务执行前失败。

## 类型化目标产物

forecast 必须引用 `application/json`，精确字节大小最多 16 MiB，对象精确包含以下字段：

| 字段 | 合同 |
| --- | --- |
| `schema` | `scenario-minute-targets.v1` |
| `scenario` | 精确案例标识 |
| `provider_id`、`provider_version` | 非空字符串，与 PredictionArtifacts 相同 |
| `available_ns` | 规范整数字符串，与返回值和请求可用时钟相同 |
| `input_sha256` | 回调调用前实际 envelope 哈希，与返回值相同 |
| `targets` | 非空严格目标行列表 |
| `source_records` | 非空声明来源列表 |
| `consumed_inputs` | 非空消费来源指针列表 |

目标行必须包含 `information_time`、`decision_time`、`entry_time`、`symbol`、`weight`，
只允许额外的可选 `order_type`。权重为 SDK 十进制字符串，时钟为规范 UTC 纳秒整数字符串。
初版限制为一个可用性切点和一组明确的信息/决策/入场时钟，所有目标行必须匹配 manifest 时钟。
要求 `information <= availability <= decision <= entry`；原有所有者更严格的时序与行情规则继续适用。

来源记录精确为 `{id,kind,sha256}`：id 唯一，kind 为 `implementation`、`dependency` 或 `artifact`，
SHA256 使用小写十六进制。这些是调用方声明，不证明依赖或来源真实性。
可检查时，另行计算并复制回调类文件的实际字节；类文件哈希不证明隐藏依赖、外部状态或实例状态。

消费记录精确为 `{pointer,sha256,available_ns}`。指针只允许完整行情行
`/resolved_manifest/inline_inputs/bars/<规范索引>`，哈希覆盖该行的规范 JSON。
重复、无法解析、不规范或哈希不同的指针失败。`available_ns` 必须等于所给行情的 `time`，
且不晚于返回的可用时钟。这明确采用 `synthetic-bar-close-convention.v1`：只验证所给事件时间相等，
数据到达与可用性采用合成约定，真实数据可用时间需另行观测并保存。
任意字段指针及真实到达时间载体不属于 v1。输入还包含未来执行行情；受信任回调在调用进程内运行，
这些证据不能证明没有隐藏前视、外部状态或遗漏依赖。

## 投影、文件和收据

所有案例及来源文件先做快照，再开始调用回调。每个案例独占 output_root 下的
`case-<案例规范哈希>/`。来源根与输出根必须分离，路径不能含符号链接别名。
重复案例 ID、已有目录、不规范路径与越界访问均失败且不覆盖。
每个目录包含 `sources/`、`execution/` 和 `receipt.json`。来源 ref 相对 `sources/`，
所有者结果 ref 仍相对 `execution/`，`ScenarioAttempt.composition` 相对最外层输出根。
复现运行应使用新的外层输出根。

投影删除旧的文件/内联目标绑定，安装精确校验后的目标行。其他输入及事件带只做等值解析，
能力、账户、设置、单位和时钟全部保留；scenario/forecast/risk 移至组合证据后，在原始请求中置 null。
不新增算术、舍入、优化器或财务账本。原 ProductResult 对象和两份所有者输出文件保持原样：
哈希对应实际执行 manifest，原始 scenario 为 null，原生结果哈希不变；不发明 `run_sha256` 字段。

严格的 `scenario-composition.v1` 收据精确包含下表字段；尚未到达的阶段对应值为 null：

| 字段 | 证据 |
| --- | --- |
| `schema`、`identity`、`status`、`stage` | 模式、案例、completed/failed 和最终阶段 |
| `original_manifest`、`original_manifest_sha256` | 原请求与规范身份 |
| `requested_manifest`、`requested_manifest_sha256` | 补入案例身份的请求与哈希 |
| `prediction_request_manifest`、`prediction_request_sha256` | 回调案例视图与哈希 |
| `input_view_projection` | `{removed:["forecast"],reason}`，解释自引用排除 |
| `source_artifacts` | 全部来源描述，包含原有 `/forecast` |
| `callback_inputs`、`callback_input_sha256` | 调用前实际 envelope 与规范哈希 |
| `prediction` | 原样 PredictionArtifacts 字段或 null |
| `target_artifact` | `{reference,snapshot,payload,sha256,source_records_status,consumed_inputs_status,availability_status,validation_status}` |
| `callback_source` | `{status,type,sha256}`；可检查文件另含 snapshot ref，否则为 unavailable |
| `lineage` | `{status,base_input_sha256,transformation_sha256,reason}`；没有载体时始终为 declared |
| `projection` | 每个变动字段的 `{field,requested,executed}` 列表 |
| `adapter` | `{id,version,source_sha256,source_files}`；实际 contracts/runner 文件哈希映射及其规范哈希 |
| `executed_manifest`、`executed_manifest_sha256` | 实际原始所有者请求与哈希 |
| `owner_call` | `{callable,manifest_sha256,artifact_root,output_root}`，唯一财务调用 |
| `owner_result` | 未改动的 SDK ProductResult JSON，含安装提供方/源码身份 |
| `failure` | 原 SDK FailureInfo `{code,message,stage,last_successful_cursor}` 或 null |
| `last_successful_checkpoint`、`checkpoint_scope` | null 和 unavailable；该原始入口不暴露保存的检查点 |
| `trust` | 受信任回调与隐藏状态限制 |

返回目标的字节先保存快照，再校验模式和时钟。拒绝的产物标为 `validation_status=rejected`，消费/可用性未验证，且不调用所有者；通过者标为 `accepted`。实测字节 SHA 与引用声明 SHA 分别保留。路径、读取、大小或哈希失败可以使目标证据不可用，不能虚构快照引用。

composition ArtifactRef 覆盖收据实际保存字节，收据不包含自己的哈希。
manifest/输入的规范身份与原始产物字节哈希是不同概念。
base/transformation 哈希没有对应载体，仍为调用方声明。重复合成路径用于复现同一案例，独立市场观测与概率估计需另行取得证据。

普通准备、回调或所有者失败会保留一个失败 attempt，后续案例继续执行。不会为获取检查点而再次调用
已失效的所有者，也不会替换原始异常。取消信号直接传播。收据保存失败不返回虚构引用；若所有者已完成，
失败 attempt 中仍保留其实际结果。已有更早失败时保留原 code/message/stage。部分文件仅用于诊断，
成功发布以独立的发布回执确认。持久调度仍属于 Runtime。

规划接口见[冲击规划](../concepts/impact-planning.zh-CN.md)。计划卖出所得在成交并送达后进入可用现金。补充的 B 对照
只阻止 A 卖出，B 行情仍可交易且有充足容量；只有确实留有现金的对照能买入 B。
原 Task 10 浮点算术、原始二进制输出和条件候选数量均未改动。

## 多个账户如何共用行情

一次运行中，行情内容和顺序完全相同的路径共用只读行情行。策略只能看到截至决策时刻的记录。各路径仍独立记账，输入存档也分别保留。

每次决策的 `bars_sha256` 是当前可见行情数组按项目 JSON 格式编码后的 SHA-256。时间向前推进时只追加新记录。原有的 `market_sha256` 仍包含决策时间，首次遇到该时刻时需要对已编码的可见部分重新计算，之后相同路径和时刻可复用。该优化只适用于策略读取行情和生成记录的过程。
