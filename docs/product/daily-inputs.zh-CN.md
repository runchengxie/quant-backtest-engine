# 日频执行输入

[English](daily-inputs.md)

Core 0.3.0 已实现独立日频图、daily-input.v1 校验和 python.daily 后端；发布仍需合并提交和精确 wheel 收据。安装 [daily] 及匹配 SDK。Task13 元数据、配置和摘要原样复用；不替代旧财务表。

## 显式原生请求

`DailyReplayRequest` 接收仓位和价格 DataFrame、`ExecutionCalendar`、
按调仓日期索引的 `ClockSet`、归属 Engine 的 `ExecutionSimConfig`、
模式（`ideal`、`capacity`、`adjusted`、`sequenced`）、价格口径、
公司行动及可选费用模型。`layout` 和 `decision_timing` 是必填的仅限关键字参数。
选择器不接受策略代码、提供方导入、可执行命令或序列化代码。

`DailyInputLayout` 显式列出 `price_col`、`mark_price_col`、
`tradable_col`、`buy_tradable_col`、`sell_tradable_col`、
`currency`、`quantity_unit`、`price_unit`，以及各流动性列的
`liquidity_units`。不用的选择器必须写为 `None`。
原有执行方使用同一价格表成交和估值，因此要求 `mark_price_col == price_col`；
尚不支持独立估值价格。人民币原始股数口径使用 `raw_share` 和
`CNY/raw_share`；复权口径使用 `adjusted_share` 和 `CNY/adjusted_share`。
流动性倍数为 1 时单位是 `CNY`，倍数为 1000 时是 `1000 CNY`。
未来 manifest 适配器必须核对币种和股数口径；manifest 的执行准入需通过适配器校验。

手数、T+1、流动性倍数及涨跌停、上市状态选择器仅保留在 `ExecutionSimConfig`。
类和解析器从 Platform 提交 `7a618bddd8fdeee5dbe37fe5b54a9698e0de5355`
迁移，基础依赖闭包只有 NumPy。缺失选中列或已启用规则所需输入时报错，不使用源默认值补齐。
证券和规则列由调用方提供。未纳入请求的旧模式参数保留在直接 API 中；
适配器必须拒绝无法表达的设置。稀疏目标不表示可以补造缺失交易日。

新请求的 `corporate_actions=()` 表示没有公司行动请求，
`legacy_corporate_actions()` 将其映射为旧接口的 `None`。
非空元组要求原始价格，并使用现有 `CorporateAction` 类及其原有归一化规则。
旧直接 API 保持原来的显式启用语义：原始价格下 `()` 启用行动证据，
复权价格下 `()` 仍报错。

## 有来源的整股分配

`quant_backtest_core.daily.stock_allocations.StockAllocation` 是仅用于日级回放的
调用方声明。`DailyReplayRequest` 和 `simulate_execution_adjusted_nav` 增加可选的
仅限关键字参数 `stock_allocations=()`、`account_ref=None`。有分配证据时必须提供
非秘密账户引用 `account_ref`，并与每条证据一致。它将证据绑定到一个模拟账户；
Engine 不验证原始凭证的真实性。

每条记录提供 `event_id`、`symbol`、`account_ref`、整数 `record_shares`、
`allocated_shares`、`available_date`、`effective_date`、`source_ref` 及小写
64 位十六进制摘要 `source_sha256`。事件和证券须匹配送股公司行动，每个事件只允许
一条分配证据。登记股数必须为正，并与本次回放实际捕获的登记日收盘持股精确一致。
两种股数及其合计不得超过 `2**53 - 1`；拒绝布尔值及非整数。

实际分配必须等于 `Decimal(record_shares) * Decimal(str(action.stock_per_share))`
的下取整或上取整。比例使用现有行动归一化后的值，并以固定且充足的十进制精度计算；
不使用浮点容差扩大边界。理论权益不足一股时可明确分配零股。暂不支持更广的再分配
机制；Engine 不替调用方选择舍入结果。

最小合约要求 `record_date < available_date <= effective_date`，且
`effective_date == ex_date`。可用日期声明证据在该日级交易时段**开盘前**已经可知，
不能仅表示日内某时可知。拒绝日内证据和除权日之后才可用的证据，不回写之前的持仓或
净值。登记日必须处于实际执行的回放区间内，暂不支持导入历史登记持股。

现有日级财务所有者在除权日确认实际整数应收股数，在 `stock_tradable_date` 单次
转为持股。现金、卖出单位和 T+1 仍由原所有者处理，不推断现金补差。启用分配时，
公司行动收据增加 `theoretical_stock_shares`、`allocated_stock_shares`、
`allocation_account_ref`、`allocation_source_ref`、`allocation_source_sha256`、
`allocation_available_date`、`allocation_effective_date`。可用日期之前实际分配和
来源字段为空，`stock_shares` 仍展示理论值；可用后该字段展示实际分配。
不传分配时保持原比例算法和表列不变。

`daily-input.v1` 可选 `settings.account_ref` 和 `tapes.stock_allocations`，后者接受
内嵌记录或哈希绑定的 `ArtifactRef`。股数字段采用规范的非负整数十进制**字符串**，
日期采用 `YYYY-MM-DD`；加载外部工件后执行同样的校验。仅支持原始价格的
`adjusted`/`sequenced` 日级回放。共享 `CorporateAction` 和分钟级合约不变。
合成验收覆盖登记 101 股、比例 0.45、明确分配 45/46 股、到账及后续合法零股清仓；
尚未验证真实账户分配凭证接入。

## 时钟与调用方提供的交易日

每个严格的 `YYYY-MM-DD` 调仓日期必须有信息、决策和准入时钟。
要求信息时间 ≤ 决策时间 ≤ 准入时间；若有独立可用时间证据，还要求可用时间 ≤ 决策时间。
准入记录最早允许下单的时间，实际成交时间由执行结果给出。其他时钟允许为空；
不对所有时钟施加统一全序。

`DailyDecisionTiming` 保存可空的信号、最早下单、执行窗口起止时间、
时序策略 ID 和交易日历引用。原生调用方已有独立时钟时，映射可以为空。
未来 ResearchClock 翻译器须完整保留字段和源约束：信息 ≤ 信号 ≤ 决策 ≤ 估值；
决策 ≤ 最早下单；窗口两端同时提供，且决策 ≤ 开始 ≤ 结束 ≤ 估值；
最早下单 ≤ 窗口结束。最早下单可以晚于窗口开始。
准入时间取两个已提供下界中的较晚者；只有一个时取该值；都没有时仍未知。
没有来源的可用时间保持未知。`utc_ns` 将有时区的时间精确转成 UTC 纳秒字符串，
不经过浮点秒数，超过 JavaScript 安全整数范围时仍保留纳秒精度。

日历日期采用日期标签口径，具体时间瞬间由带时区的时钟字段表示。`ExecutionCalendar.from_dates`
校验严格有效日期并排序、去重，保留系统已安装的 IANA 时区标识原文。
语义摘要对 UTF-8 JSON 计算哈希：键依次为 `schema`、`timezone`、
`open_dates`；schema 为 `execution-calendar.v1`；`ensure_ascii=True`；
逗号和冒号紧凑分隔；无 BOM；末尾恰好一个 LF。构造器拒绝摘要不符。
`ArtifactRef.sha256` 独立标识原始文件的准确字节，不必等于语义摘要。

`execution_dates(calendar, start=..., end=...)` 包含两端。
`execution_date_map(signal_dates, shift_days, calendar)` 保留原有算术：
位移 ≤ 0 时选信号当日或之后第一个已提供交易日；正位移 N 时选严格晚于信号的第 N 个。
耗尽时新映射保留键并返回 `None`，旧封装省略这些键。
空日历不会访问提供方、生成工作日或调用未来日期回调。
日期元组和摘要不能证明真实市场日历的覆盖范围。未来可执行输入校验须对照已提供交易日
检查目标覆盖，不能凭空增加“日历覆盖权威”字段或承诺。

## 有支持证据的摘要与未知值

`summarize_execution(daily, fills, evidence=...)` 只返回
`daily_return`、`cumulative_return`、`turnover`、`total_fees` 和
`valuation_complete`。`DailySummaryEvidence` 不可变，
schema 为 `daily-summary-evidence.v1`，声明两张表分别可用或不可用，
估值完整性和外部资金流为零的标志与日表行序严格对齐。
可用状态要求完整覆盖声明运行区间，并保留显式空结果及其证据。
这些声明由执行方或调用方提供，来源认证需独立核实。状态矛盾或行数不符时报错。

估值标志 True 表示该收益区间的期初、期末价格、现金、持仓和应收项完整。
零资金流标志 True 表示整个区间有完整的无外部注资证据，包括初始到首行的区间。
只有两个标志均为 True 且有限的执行方 `executed_return` 才能保留；
未知位置保留 `None`。累计收益按完整、有支持的有序序列执行原来的乘积减一，
不能删除未知行后复合。例如初始净值 100、两期末净值 110 和 99、
执行方收益 0.1 与 -0.1，累计收益为 -0.01。

估值完整但有存入资金时，`valuation_complete` 仍可为 True，收益则未知。
此接口不做资金流调整；精确 `CapitalObservation` 路径仍要求原有的完整初始、
有序资金流前后观测。显式支持的空日表返回 `()`、0.0、True；
不可用的空日表返回 `()`、None、False。

在支持具名的原始计算口径之前，换手率保持未知，不能把货币成交额当作比率。
费用只汇总单一、声明完整的实际成交表中的有限 `cost_commission`、
`cost_stamp_tax` 和 `cost_transfer_fee`。有这三列且显式支持的空成交表费用为零；
缺少状态、列或分项时为未知。不回退日表，不叠加日表与成交表，
不再加入 `transaction_cost`，也不二次扣除现金费用或冲击。

原有财务表、期间和换手率口径、算术仍由迁移的执行实现负责。
IC、alpha 和广泛研究统计仍归 Platform；Task 15 通过兼容封装从归属明确的财务结果
重建原有研究统计，包括 H1/H2 求和，并保留结果类身份。
此保守摘要不表示与原有研究统计字典等价。

## 产品协议和示例

完整合成请求见仓库 tests/fixtures/product/daily.json，日历为 daily-calendar.json。输入必须恰好是 positions、pricing；corporate_actions 带必须显式存在。settings 包含 mode、config、layout、decision_clocks、decision_timing、fee_model，拒绝未知字段。配置十进制参数、权重、价格、流动性和费率使用十进制字符串；时钟是精确 UTC 纳秒字符串。

Python layout.liquidity_units 仍是映射；协议将其编码为 [{"column":"amount","unit":"CNY"}]，避免动态列名与金额键冲突。拒绝重复列、未知记录字段及单位不匹配。fee_model 仅接受 null、detailed 或 dated 固定结构，不接受模块路径。portfolio_value 必须等于初始现金。产品限定 CNY、Asia/Shanghai、显式原始/复权股数单位。

run_daily 不支持 policy、scenario、flow、risk 或 forecast 转换，也不支持检查点/恢复。ideal 不能带交易限制；capacity 支持流动性/参与率限制、通用或分买卖方向的交易许可、执行窗口及连续零成交中止，但在执行前拒绝 `enforce_price_limits`、`enforce_listing_status`、`enforce_t1`、非空 `round_lot`/`sell_round_lot`、公司行动及费用。capacity 要求 `unfilled_buy_action=keep_cash` 和 `unfilled_sell_action=keep_position`，拒绝其他策略；该模式没有股数/现金/费用账本；调整/顺序模式保留真实模拟股数和现金路径。每个收益区间要求期初和期末估值均完整。新运行以有限正数的配置现金开始，没有持仓或应收项；默认估值策略下，后续区间要求相邻两个账本日的实际持股及未到账股票权益都有正的有限当前价格；未来目标及已卖出的零持仓证券不需要价格。缺价使当期和下一期收益均未知，两个端点再次完整后才恢复支持。原有沿用价格的净值和收益仍原样保留在原始表中。调整/顺序模式在执行前拒绝启用 `enforce_listing_status`，因为保留的买入路径未实现该约束。

## 已安装合成样例

使用对应的普通 wheel 执行仓库中的合成样例：

```sh
quant-backtest capabilities python.daily
quant-backtest run-manifest tests/fixtures/product/daily.json \
  --artifact-root tests/fixtures/product --output-root "$DAILY_OUTPUT"
```

中立适配器保留显式流动性列及其单位声明，不采用旧解析器自动追加 `amount` 的默认行为。自定义 `turnover_cny` 列只需声明自身的 CNY 单位，无需额外的 `amount` 列。直接调用旧解析器的默认行为保持不变。

## 实际持仓端点估值证据

`ExecutionAdjustedNavResult.valuation_marks` 是新增的可选 DataFrame，
旧构造方式默认得到 `None`。成功的 ideal、adjusted 和 sequenced 执行方在
每日执行完成后，直接从自身股数、现金及权益账本生成一条证据，与 `daily`
逐行对应。不会通过重放目标或成交推导持仓，原有日表、订单、成交、现金及
公司行动算术保持不变。

字段为 `trade_date`（与日表一致的 YYYYMMDD）、`held_symbols`、
`held_count`、`stock_receivable_symbols`、`required_marks`、`current_marks`、
`missing_symbols`、`cash_complete`、`receivables_complete`、`endpoint_complete`
及 `reason`。证券集合是排序后的元组，在 JSON 中为数组。需要价格的是正持股
与正的未到账股票权益的并集。默认 `current_mark_only` 策略只使用当日提供的正有限价格认证端点。沿用的旧价格
可以维持原始净值，但不计作当前价格。下述显式停牌策略可以通过单独记录的
旧价格证据认证端点。

现金、应收现金及应收股票价值必须有限。已卖出持股但保留已知应收现金时，
不再要求该股票价格；未到账股票权益仍须有当前原始价格，原有公司行动
缺价拒绝规则继续生效。成功原因是 `current_marks`、`cash_only` 或
`cash_and_receivables`；失败原因以分号连接，可为 `missing_current_price`、
`invalid_position_quantity`、`nonfinite_cash` 或 `nonfinite_receivable`。

`run_daily` 遇到缺失的执行方证据时保留未知，逐行不对齐时拒绝。收益区间
必须相邻两个端点均完整；首个期初使用新运行已知的初始现金状态。因此缺价
恢复当日，以上一个不完整端点为起点的收益仍未知。证据只检查提供的价格，
不独立认证数据来源。产品在原始 `tables` 和 `owner_tables` 中保留
`valuation_marks`，标准化经济事件表 `valuations` 仍不可用。capacity
没有对应账本，不因此获得估值完整认证。


## 显式停牌估值 {#explicit-suspension-valuation}

`ExecutionSimConfig` 接受三个可选字段。旧 `daily-input.v1` 请求可以全部省略，
保持默认行为。

| 字段 | 默认值 | 启用要求 |
| --- | --- | --- |
| `valuation_policy` | `current_mark_only` | `suspended_last_quote` |
| `valuation_suspension_col` | `None` | 独立、非空且无首尾空格的布尔列名 |
| `valuation_max_stale_sessions` | `None` | 正整数，布尔值不算整数 |

该策略仅适用于 `adjusted`/`sequenced` 模式下的复权合成总回报单位，且不能有公司行动事件。
原始股数、ideal 和 capacity 请求会被拒绝。公司行动引用先加载再校验，只有空事件表才能执行。
直接调用 `simulate_execution_adjusted_nav`
时须传入 `price_basis="adjusted"`，并保持 `corporate_actions=None`；直接接口对复权口径
下 `()` 的原有拒绝行为不变。停牌列必须与所有声明的执行输入不同，包括价格、通用及分买卖方向的交易许可、涨跌停、
上市状态选择器、流动性列以及 `trade_date`、`symbol`。
该列是调用方提供的停牌声明，不从缺价或买卖受限推断。协议要求每条价格记录带有所选列，
值为布尔值或 null。缺行、null 及原生输入中的未知值都不证明停牌，只有实际布尔值 `True`
才能满足条件。

例如，合成数据调用方可以明确选择：

```python
config = ExecutionSimConfig(
    enabled=True,
    valuation_policy="suspended_last_quote",
    valuation_suspension_col="is_suspended",
    valuation_max_stale_sessions=2,
)
```

当日有正有限价格时始终使用当日价格。没有有效当前价格时，实际持有的证券须同时满足：
停牌标志明确为真、实际账本已有正有限缓存价格、该价格与严格早于当日的最近一条有效报价
一致，且价格年龄不超过配置上限。年龄按整个回放提供的交易日计算，包含该证券没有报价的
交易日；前一个交易日的年龄为 1。只查询严格早于当日的日期，不用未来观察值补齐。
`prepare_execution_tables` 须启用停牌策略，并使用与回放一致的停牌列。预处理表绑定当时保留的
执行选择器；即使回放参数省略原来的交易许可，缺少或冲突的投影元数据仍会被拒绝。

启用策略后，预处理将价格键的副本归一为日频交易日标签进行校验，再拒绝所有重复的 `(trade_date, symbol)`
键，包括完全相同的记录及任意顺序的矛盾停牌标志，不先保留第一行。默认策略下的直接接口
保留原有第一行处理方式；中立回放请求原本就会拒绝重复价格键。此校验不改变可执行日期的解析。

该策略只认证原有账本估值，不改变现金、持仓、费用、目标规模、成交逻辑或可执行价格。
缺少可执行报价时仍然不能成交。停牌价格可能已经失真；端点完整只表示**在声明策略下完整**，
不证明公允价值或实际清算所得。公司行动、股票权益、退市回收价值及未知停牌信息均不在此
策略的支持范围内。原始股数支持需要另行定义公司行动和权益估值契约。

`valuation_marks` 新增 `valuation_policy`、`policy_valued_symbols`、
`policy_quote_dates`、`policy_quote_ages` 和 `unresolved_symbols`。
策略估值证券按名称排序；报价日期（ISO 日期标签）和整数交易日年龄为同序对应的元组。
空集合为 `()`，JSON 中为数组，即使所有行都没有沿用价格，也能保存为 Parquet。
产品结果协议中的数值年龄使用十进制字符串。`current_marks` 和 `missing_symbols` 仍然只
描述当前报价；沿用旧价的证券仍留在 `missing_symbols`，但从 `unresolved_symbols` 移除。
成功原因 `suspended_last_quote` 标识旧价证据；部分完整的混合端点还可能包含
`missing_current_price`。摘要收益仍要求相邻两个端点均完整。标准化的 `valuations`
事件表仍不可用。


原生 `execution_summary` 和标准化产品 `summary` 均提供 `valuation_policy` 和
`policy_valued_endpoints`。后者统计至少有一个沿用旧价证券的期末端点数量，也包含因其他证券
仍缺证据而不完整的混合端点；默认策略下为零。原生数量是整数，产品协议使用十进制字符串。
消费者必须将这两个字段与 `valuation_complete` 一同保留：声明策略下完整，不表示所有价格
都是当前报价。

## 本地前一交易日决策回调

配置档 `local-asia-shanghai-regular-prior-close.v1` 仅支持 `Asia/Shanghai`
常规交易日，以前一交易日 15:00 为收盘截止点；拒绝其他日历时区。
调用方须提供常规交易日。只有日期的日历不能证明交易所实际交易时段，
本配置档不支持提前收盘或其他市场日历。

原生 Python 可显式调用 `run_daily(request, decision_policy=policy,
decision_universe=("A", "B"))`。`policy(observation)` 返回股票与目标权重的映射。
两个参数必须同时提供，仅支持 `adjusted` 模式。JSON manifest、CLI、远程 worker
及检查点恢复均不支持。调用方负责记录函数版本、策略输入与复现依据；本地函数是可信代码，
此接口不是安全沙箱。

请求中非空的静态 `positions` 只声明完整且固定的调仓日、执行日安排；启用回调后忽略其中权重。
每次决策可使用一行零权重占位，仍须通过已有请求校验。调仓日必须是日历中执行日的前一交易日，
决策时钟须在上海时区该日 15:00 至午夜之前，并严格早于执行时钟。日历须包含这些调仓日；
报价仍须覆盖每个执行交易日。候选股票集合在整次运行中固定，并须出现在报价中。
日期费用表必须在调用回调前覆盖候选集合的市场及所有给定执行日期。

执行日处理之前，由同一个财务账本提供不可变的 `DailyDecisionObservation`
（位于 `daily.decision_policy`）：声明的调仓日、执行日、决策时间戳、最近完成的交易日、
实际现金、正持股数量以及不可变的未完成订单残量。首次状态为全现金初始化，
`completed_session=None`；后续状态必须截止到声明的调仓日。
此时尚未处理执行日公司行为、价格刷新与成交，不提供报价、估值、NAV 或未来交易条件。
`sellable_shares` 与 `receivables` 明确为 `None`（未知），不能将前日 T+1 限额
或不完整的权益信息推断为今日可卖数量。实际持股也不代表可以卖出。

返回权重须为有限非负数，拒绝 Python 和 NumPy 布尔值，总和不超过一，键只能来自显式候选集合；空映射表示目标为现金。
非法目标会在该执行日处理前报错。原账本继续生成与取消订单、撮合、计费和核算，
不从计划名单或成交反推持仓。买入失败不会成为已持有股票，卖出失败的残仓继续计入持股。
每个声明的执行日仅回调一次，不能新增交易日。默认静态调用行为不变。
此次不增加状态恢复、外部现金流、完整应收权益反馈或成交时策略回调，也不代表原策略等价复现。

实际持股数量足以判断名单成员，但不支持按持仓权重偏差决定是否调仓的 band。
后者需要前一已完成交易日的已确认估值和组合 NAV；任一未知时必须拒绝作出该判断，
不能用执行日报价或目标权重替代估值证据。

## 显式本地日频决策（v2）

Python 配置档 `local-asia-shanghai-regular-prior-close.v2` 沿用 v1 的单一财务所有者和
前一交易日决策时钟，通过 `run_daily(..., decision_profile=DAILY_DECISION_INTENTS_PROFILE)`
显式选择。从 `quant_backtest_core.daily.decision_policy` 导入该常量、`NoRebalance` 和
`Rebalance`。默认 v1 映射接口及静态回放财务表保持原有行为，v1 的 `{}` 仍表示清仓。
v2 必须返回有类型的决策：

- `NoRebalance("reason_code")` 跳过策略目标创建、取消和目标现金重设。成交、到期、连续
  零成交中止、公司行动、结算和 T+1 更新照常执行。结果记录明确的跳过原因。
- `Rebalance(weights, no_order_symbols=frozenset())` 对未保护证券执行完整目标语义。
  空权重仍清理未保护持仓；零权重表示卖出。权重键与保护集合不得相交，包括零权重；证券
  必须属于显式证券范围，权重须为非布尔、有限、非负数，总和不超过一。

保护中的挂单保留原对象、剩余数量和金额、创建日、期限、成交历史及原生费用身份；仍可能
成交或到期，公司行动也可能取消它们。跳过决策不会续期。原生费用组包含交易日期，保护
不会把多个交易日的最低佣金合并。

v2 百分比目标，以及所有含保护证券的调仓（包括空权重），在策略改动订单前都要求完整的
执行日所有者估值。后者限制保证无主动权重时目标现金诊断也有依据。`NoRebalance` 无需
估值。保护持仓及股票权益、保护买单剩余义务和主动目标金额合计超过 NAV 时，所有者拒绝
该混合目标；不预支保护卖单所得，不私下归一化权重。实际成交仍受原生可用现金及费用
约束。目标现金为扣除主动目标、保护敞口及保护买单剩余义务后的非负余额，尚未扣费；它
记录本次计划，挂单之后到期不会重算该值。若执行日公司行动已发生，后续决策失败不会
撤销这些原生行动。

v2 观察值的不可变 `valuation` 初始为 `None`；之后依据同一所有者每日 NAV 与端点行情
覆盖，保存上一完成交易日快照，早于下一执行日报价或行动。快照包含各证券持股和股票
权益数量及价值、实际价格字段、数量及价格口径、币种、现金和应收完整性、估值策略、
报价来源交易日及年龄、缺失原因。只有覆盖完整且所有者 NAV 为有限正数时才提供 `nav`，
否则为 `None`。旧账本有限 NAV 或历史缓存价格本身不构成确认依据。行情区分 `current`、
停牌策略估值 `policy_valued` 和 `unknown`，策略值不会变成当前报价。只有日期的数据
保持来源和估值时间戳为 `None`、`time_semantics="session_date_only"`、
`close_confirmed=False`。尤其 `adj_open` 是所有者执行价估值，不是确认收盘价的证据。

设置 `require_completed_valuation=True`，可在调用策略和下一执行日公司行动前，拒绝
缺失的已完成估值。该要求针对所有者声明的实际估值口径，不代表收盘价能力。
`allow_initial_cash_bootstrap=True` 仅放行全新现金账户：配置现金为有限正数，没有持仓、
权益或挂单，且快照仍为 `None`。两个标志必须为布尔值且只用于 v2；启用初始现金放行也
要求启用估值门禁。系统不会隐式替换决策。JSON、CLI 策略传输、恢复、外部资金流及确认
收盘估值不属于这个本地配置档。

v2 执行日计划被拒绝时抛出 `DailyPlanningRejected`，它是 `ValueError` 子类，位于
`daily.decision_intents`。不可变的 `context` 记录原因码、`stage="entry_planning"`、
执行日期、原生现金及持股，以及仅该执行日已经发生的公司行动记录和原生订单取消记录；
此时尚未发生策略目标取消。`account_complete=False` 明确表示这只是诊断快照，不能作为
完整账户结果或恢复点。原生行动不回滚。其他验证错误保留各自错误路径，这个异常不会
掩盖无关的财务或输入故障。

### 显式允许计划失败后继续

`run_daily(..., planning_failure_policy="skip_rebalance")` 仅支持带原生 v2 策略的
adjusted 回放。默认 `"raise"` 保留上述异常及默认财务表。未知值和不兼容配置档会在账户
处理前被拒绝；该运行时选项不改变请求或请求指纹。

仅消费所有者的 `incomplete_entry_valuation`、`unvalued_protected_stock_right` 和
`protected_budget_exceeded` 三类计划门禁。它们发生在执行日公司行动和原生取消之后，
策略取消订单、创建目标和修改目标现金之前。跳过本次新调仓，同一账本继续自然挂单成交、
到期、T+1、费用、公司行动及每日估值；原生行动不回滚，旧订单保留原身份和期限。
未知计划原因及其他错误仍抛出异常。

只有显式启用的结果新增 `summary["planning_failures"]`，包含 `policy`、
`skipped_rebalance_count` 和 `records`。每条记录包含
`actual_outcome="skip_rebalance"`、`reason_code`、`entry_date`、
`strategy_order_actions_changed=False`、`native_continued=True`。独立的策略决策日志仍记录
前一交易日提出的决策。两类日志都不认证估值完整：缺失行情和未知区间收益继续按原覆盖
规则保留未知。跳过操作不从异常快照恢复账户、不补价，也不证明实际容量。

## 可选的原始股数卖出尝试诊断

进程内Python原生日频账户可在启用模拟器、`mode="adjusted"`、明确
`price_basis="raw"`时设置`ExecutionSimConfig(record_sell_attempts=True)`。
这里adjusted模式指执行调整后的账户回放，不是复权价格。开启此选项时，其他模式、
复权价格和未明确的价格口径均不支持。序列化`daily-input.v1`配置尚未接入此选项。
既有市场规则准入限制继续适用。

默认关闭：`result.sell_attempts is None`，summary没有新增诊断元数据。
开启后返回有固定类型的DataFrame；没有符合条件的卖单访问时返回同类型空表，
并提供`summary.sell_attempt_diagnostics`。诊断只记录实际计算，不改变请求、
取整、费用、成交、现金、持仓或估值，也不认证历史原因、连续估值、真实市场冲击
或账户完整性。

表的schema为`daily.raw-sell-attempt.v1`：

| 字段 | 类型与含义 |
| --- | --- |
| `schema_version`、`phase`、`side` | 文本：schema、逻辑阶段`native_sell_attempt`和`sell`；不是实测盘中事件 |
| `order_key`、`attempt_key`、`trade_date`、`attempt_ordinal`、`symbol` | run内订单键；订单/交易日/序号的尝试键；ISO交易日期；uint32序号；原生证券标识 |
| `outcome`、`stop_stage`、`reason_code` | `filled`或`not_filled`、实际停止阶段和下述分支原因 |
| `original_requested_quantity`、`original_requested_notional` | 原生初始请求；原本只有金额请求时，原始股数为空 |
| `remaining_request_quantity`、`remaining_request_notional` | 尝试修改账户前的原生剩余请求，仅记录已计算值 |
| `pre_trade_shares`、`pre_trade_sellable_shares` | 到达数量计算阶段时的原生持有股数和受T+1约束的可卖股数 |
| `capacity_notional`、`capacity_quantity`、`pre_lot_quantity`、`post_lot_quantity` | 既有容量，以及请求/容量/可卖约束后的数量和既有整手处理前后数量 |
| `observed_execution_price`、`actual_fill_quantity`、`filled_notional` | 原生观察到的价格和实际入账成交；候选数量为正不等于已经成交 |
| `reservation_status`、`reserved_shares` | 恒为`unsupported`和空值；此路径没有独立预留股数契约 |

数值观察使用原生binary64的float64，单位沿既有原始股数/货币，不引入另一套金额
或数量账本。非有限值和未计算值为空；实际成交股数/金额只有在已观察到正常未入账
结果时才记录零。上市、跌停或缺价提前退出时，后续数量字段保持空值。不得将空值
补零，也不得把持有减可卖解释为预留股数。

原因包括`listing_not_tradable`、`limit_down_gate`、`missing_execution_price`、
`zero_capacity`、`zero_pre_lot_quantity`、`zero_after_lot_quantization`、
`below_notional_threshold`、`fee_cash_not_committed`和`filled`。既有容量计算合并了
门控和流动性条件，因此`zero_capacity`不标明其中哪项导致结果，也不表示券商或
交易所拒单。部分成交同样是`filled`，剩余持仓不是推测失败原因的依据。
进入卖出循环前已经完成的订单不算一次尝试。

订单键复用既有原生费用订单键的形成日、入场日、方向、证券和起始交易日索引；
尝试键再加实际交易日和同订单/交易日内的访问序号。关联必须带外层run身份，
这些键不代表跨run、账户、版本或输入排序变化后仍稳定的真实订单身份。
调用方在表外保留run、源码、依赖及冻结输入哈希，不另造engine manifest或账户账本。
最终订单状态仍是后来的汇总，不能代替同日尝试记录。

异常原样抛出，不保证异常退出时trace持久化；失败run中缺少trace不证明从未尝试。
本原始股数路径不会因此获得仅复权价格支持的`suspended_last_quote`政策，
也不会获得通用缓存估值的来源日期或年龄。
