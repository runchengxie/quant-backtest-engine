# 显式部分资本调仓

[English](partial-capital.md)

可选本地 profile `DAILY_PARTIAL_CAPITAL_PROFILE` 允许调用方明确将部分已有持仓排除在**可部署的调仓资本**之外。原生持仓数量和全账户估值保持原义，不将被排除资产的经济价值记零、不做退市清算，也不建立第二条 NAV。全账户所需报价缺失时，严格收益仍然未知。

profile 从 `quant_backtest_core.daily.decision_policy` 导入，独立意图 `PartialCapitalRebalance` 从 `daily.decision_intents` 导入，检查和投影函数在 `daily.partial_capital`。profile 字符串为 `local-asia-shanghai-regular-prior-close.partial-capital.v1`。旧 v1/v2 拒绝新意图；新 profile 同时接受原义不变的完整账户 `Rebalance` 和 `NoRebalance`。初始全现金账户须显式检查后使用普通 `Rebalance`，不能用空排除集冒充部分资本意图。

## 支持范围与共享投影

只支持 adjusted 分数股、CNY、`current_mark_only`、有限非负现金和多头数量，无企业行动账本、无应收权益。raw 股份和旧报价停牌估值政策不在支持范围内。价格字段由请求明确绑定，不推断供应商列名，也不把执行价格改称另一决策时钟的价格。

不可变 `PartialCapitalState` 保存日期及阶段、原生现金、持仓、当期价格、未完订单、价格/数量/币种元数据、完整性标记和明确的企业行动/应收证据。映射和订单记录均复制并冻结；它只是观察视图，不是新账本。

```python
state = partial_capital_state_from_observation(
    observation, price_field=request.layout.price_col
)
projection = project_partial_capital(
    state,
    excluded_capital_symbols=frozenset({"A"}),
    no_order_symbols=frozenset({"A"}),
)
intent = PartialCapitalRebalance(
    {"B": 0.5}, frozenset({"A"}), frozenset({"A"})
)
```

D 日检查函数要求：声明的完成日期与 owner 估值日期一致；决策纳秒时间戳在同日收盘后，entry 日期更晚；口径为 `owner_execution_mark`、调用方绑定的价格字段及 `adjusted_share`/`adjusted`/`CNY`；现金、数量、应收完整；实际现金、持仓及报价金额互相一致。只有来源为当日且龄期为零的 current 标记才能成为当期价格。unknown 保留为 `None`，不能将缓存价格重标为 current。全现金初始状态没有完成估值，不能通过此函数。

entry 时，owner 在自然事件后、策略订单前，从实际现金、数量和当期执行报价构造 `entry_before_strategy` 视图，不冒称该时点已完成当日估值。两个阶段使用同一个公开投影公式：

`K = 现金 + 非排除持仓的当期价格 × 数量之和`。

`PartialCapitalProjection` 返回 `capital`、`included_values`、`protected_current_value`、`protected_buy_obligations` 和 `excluded_quantities`。它们只用于新订单预算，不是 NAV 或收益序列。目标权重以 K 为分母；仍计入的保护持仓和其未完买单义务分别预留一次预算。被排除持仓的缓存金额既不可支配，也不会再扣一次。

## 排除与执行规则

排除集 E 必须非空、对应原生正持仓，并属于 `no_order_symbols` 的子集；目标与保护名称不能重叠。所有缺少当期价格的已有持仓必须位于 E。E 上任何未完买单或卖单都会拒绝部分资本规划，防止自然订单改变隔离数量。其他保护订单沿用原有生命周期。报价恢复不会自动移除 E；调用方须在后续意图中明确重新纳入。

实际 entry 重新验证冻结的 E。非 E 名称出现新缺价时，不能静默扩大 E。只有预算通过后才取消或创建策略订单。现金、成交、数量、费用和全账户估值继续由现有模拟器负责。

合成示例：现金200，A40股、B40股，价格均10。排除 A 后 K600；B 的半 K 目标为300，因此卖出100的 B，A40股不动。A 缺价时，缓存数值账户可能仍显示1000，但严格全账户收益未知。A 恢复为12、仍明确留在 E 时，K 仍只按现金和 B 计算。费用继续通过原生模型减少现金，不重复扣费。

## 错误类型与实际审计

`PartialCapitalProjectionError(ValueError)` 提供只读 `reason_code`。

| 错误码 | 含义 |
| --- | --- |
| `pending_excluded_order` | E 有未完买单或卖单。 |
| `missing_current_mark` | 非排除持仓缺少当期价格。 |
| `nonpositive_capital` | 没有正的可部署 K。 |
| `invalid_state` | 现金、数量、完整性或订单证据无效。 |
| `unsupported_basis` | 字段、单位、币种、估值政策、企业行动或权益口径未知或不支持。 |
| `invalid_exclusion` | 排除集为空、无效、不受保护或不对应正持仓。 |
| `invalid_session` | 完成日期或决策时钟不一致。 |
| `invalid_mark_evidence` | 数量、当期价格来源或金额证据矛盾。 |

调用方只能按自己的明确政策，将 `pending_excluded_order` 或 `nonpositive_capital` 转成 `NoRebalance`；其他输入错误应继续抛出。实际 entry 只有 `missing_current_mark` 映射为原有 `incomplete_entry_valuation`。显式选择 `planning_failure_policy="skip_rebalance"` 后，可跳过该次规划并继续 owner 自然处理。保护预算不足仍沿用原有跳过规则；不把不支持口径或证据错误加入可恢复名单。

`summary["decision_policy"]["decisions"]` 单独记录 D 日提案：`action="partial_capital_rebalance"`、`excluded_capital_symbols`、`no_order_symbols`、`decision_capital`、`capital_basis`。

仅新 profile 返回 `summary["partial_capital"]`，包含 `basis`、`planned_rebalance_count`、`skipped_rebalance_count` 和 `records`。实际 entry 记录包括：

- `rebalance_date`、`entry_date`、实际 `excluded_quantities`；
- `capital`、`protected_current_value`、`protected_buy_obligations`，投影未通过时可能为空；
- 原有 entry 完整性 `full_account_complete`，不修改其含义；
- `actual_outcome`（`planned`、`skip_rebalance`、`rejected`）和 `reason_code`。

`planned` 只代表订单计划被接受，不代表成交。原有规划失败审计和可选持仓快照仍分别保留。旧 v1/v2 摘要不增加资本审计键。观察 dataclass 新增可选 `corporate_actions_present`：新 profile 填入 owner 实际证据，其他 profile 为 `None`，所以字段枚举及 asdict 有增量结构变化。产品 wire 契约没有新增序列化策略选择器。
