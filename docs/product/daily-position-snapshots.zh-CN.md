# 日频持仓快照

[English](daily-position-snapshots.md)

调用 `run_daily(request, retain_daily_positions=True)` 可保留 adjusted 账户逐日、逐股的完成时点持仓。参数默认为 false，此时 `position_snapshots` 为 `None`。ideal、capacity、sequenced 路径不支持此选项，会在执行前拒绝；底层 adjusted 模拟器接受相同布尔参数。

`result.position_snapshots` 直接读取同一账户完成当日原生事件与成交后的持仓数量，不反推成交、不维护第二套账本。现有现金、NAV、订单、成交、费用、严格估值以及 raw 企业行动 `holdings` 均不改变。空账户或空运行返回列结构一致的空表，不造零持仓行。

| 字段 | 含义 |
| --- | --- |
| `trade_date`、`symbol`、`shares` | 完成日期、证券及原生持有数量。 |
| `sellable_shares` | 空值。账户没有单独认证的日终 T+1 可卖余额，日内卖出额度不能充当日终余额。 |
| `stock_receivable_shares`、`cash_receivable` | 原生企业行动应收权益，不推断新权益。 |
| `current_mark` | 当期有效执行价格，缺失时为空。 |
| `strict_mark`、`strict_held_value`、`strict_stock_receivable_value` | 当期价格或已获现有显式估值政策认可的价格及对应金额；未知时为空。逐股有效不代表全账户完整。 |
| `numeric_mark`、`numeric_held_value`、`numeric_stock_receivable_value` | 原有数值轨迹使用的当期价格或账户缓存价格及金额。仅有缓存不能证明完整。 |
| `mark_status` | `current`、`policy_valued` 或 `unknown`。只有现有显式、有期限的停牌估值政策能认可旧报价。 |
| `numeric_quote_date`、`numeric_quote_age_sessions` | 账户缓存实际观察到的报价日期，以及按完整输入交易日历计算的龄期。不读取未来报价推断。 |
| `endpoint_complete`、`valuation_policy` | 原有全账户时点完整性和估值政策，保持不变。 |
| `price_field`、`quantity_basis`、`price_basis`、`currency` | 请求声明的字段、数量口径、价格口径及币种。底层调用没有元数据时，相应单位或币种留空。 |

现金仍在 `daily` 中，不逐股重复。快照金额可与原账户数值持仓金额、应收权益对账，但不能修补缺价，也不能将缓存轨迹认证为完整业绩。缺价不等于退市。上市状态只约束交易，不消灭股份、不生成回收现金、不授权减记。本选项保留已有 raw 分红、送股语义，不新增退市清算契约。

结果 dataclass 新增可选字段，因此即使不开启快照，`dataclasses.asdict` 与字段枚举也会包含 `position_snapshots=None`。现有金融表和摘要保持不变，但不承诺结果对象序列化后逐字节一致。raw 股票应收权益仍须满足现有有效原始报价校验；缺价时继续拒绝处理，不放宽规则。
