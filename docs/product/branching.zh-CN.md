# 受限的分钟会话分支

[English](branching.md)

分钟描述符声明 `future_bar_fork` 能力；它只适用于下述受限的本地活跃 Session，
不代表通用远程恢复接口。

若采用接收行情视图的双参数策略，可先调用 `quant_backtest_core.scenarios` 中的
`market_session_policy(manifest, context=context, policy=fresh_market_policy)`，
再将适配器传给 `open_session` 或 `fork_session`。子适配器须基于子 manifest 创建，
以便后续行情视图使用子路径数据；仍要求显式零占位权重以及信息时点等于决策时点。
每个适配器都须配一个全新的底层策略，隐藏的共享子对象仍由调用方负责。
原始 Session manifest 拒绝 scenario/forecast/risk 转换。
矩阵组合与原始活跃 Session 是不同接口，[实验矩阵](experiments.zh-CN.md)仍采用完整独立运行。

`fork_session(parent, child_manifest, context=child_context, policy=fresh_policy)`
在父会话最后一个成功处理的事件边界创建独立的分钟财务会话。
返回的 `BranchedSession` 包含 `session` 和不可变的 `BranchReceipt`。
这是供受控反事实实验使用的显式本地能力；普通检查点恢复仍要求输入完全一致。

```python
from quant_backtest_core.sessions.branching import fork_session
from quant_backtest_core.sessions.policies import TargetWeights

branch = fork_session(
    parent, child_manifest, context=child_context, policy=TargetWeights()
)
child_result = branch.session.finish()
receipt = branch.receipt
```

父会话必须处于健康、未结束状态，至少处理过一个事件，并且还有未来事件。
创建分支不会重放历史事件或调用历史策略决策。原生执行器仍是唯一的财务账本。
待成交订单的对象引用关系、现金、持仓、T+1 数量、公司行动权益、估值、资金流账目、
延迟回报、策略状态和冲击状态均通过现有无损检查点编码复制。
子会话保留根据自身输入构造的未来行情和事件时间表。

只允许修改既有未来行情行中的开高低收、成交量、成交额、涨跌停价格和 `tradable`。
修改行的 `interval_start` 必须**严格晚于**分支时钟。
行数量、顺序、证券代码、时间戳、区间和来源字段必须一致。
目标权重、全部财务事件带、日历、账户配置、回报延迟、冲击系数、策略身份以及
执行器与源码身份必须一致。加载后的清单除 `output_uri` 外，其余内容必须一致。
父子输出目标必须不同，也会检查路径解析后的别名；普通输出写入器仍拒绝覆盖既有文件。

必须传入另一个全新策略对象，其实现类型和初始状态与父策略完全相同。
策略的 `state()` 必须包含完整配置和随机数生成器状态，`restore_state()` 必须准确恢复。
分支会验证原始初始绑定和恢复后的状态往返一致性。
本接口无法审计任意本地 Python 行为或未捕获的外部状态：策略仍属于受信任的本地代码。
不要让策略共享可变外部对象，也不要在创建分支时并发修改会话。

父检查点的原始字节、摘要和输入身份保持不变。现有原生恢复逻辑会使用原始输入验证
父检查点，绝不通过改写绑定来接受变化后的行情。
新生成的子检查点绑定子会话自身的输入。单独的回执记录父检查点与初始子检查点原始字节的 SHA-256、
父子清单哈希、UTC 纳秒分支时钟和游标。需要保留实验血缘时，应将回执与实验输出一起
保存；回执本身不是财务结果证据。

## 从同一存档继续运行多条路径

先让父账户走到分叉时刻，再一次传入多个未来行情方案。每个方案使用独立的输出位置和全新的同类策略。引擎只读取和解码一次父存档，逐个验证子路径，保留各自的挂单、回报和账户状态。只允许修改分叉后才开始的行情区间，不能在这里更换策略。普通实验矩阵仍独立运行。

```python
from quant_backtest_core.sessions import fork_sessions
from quant_backtest_core.sessions.policies import TargetWeights

branches = fork_sessions(parent, [
    (first_manifest, first_context, TargetWeights()),
    (second_manifest, second_context, TargetWeights()),
])
results = [branch.session.finish() for branch in branches]
```

## 同一账户，下一次调仓怎么选？

使用内置目标权重策略时，可以从最后一次成功存档开始，对比清仓、减仓和加仓。每份子请求只允许修改存档时刻之后的内联目标权重和输出位置。行情、证券、决策及下单时刻必须一致。已有挂单、尚未送到的回报和持仓锁定仍然有效，目标变化不保证成交。分支回执使用 `minute-decision-branch.v1`。不要用这个接口替换策略代码。

```python
from quant_backtest_core.sessions import fork_decisions

branches = fork_decisions(parent, [(exit_manifest, exit_context),
                                   (add_manifest, add_context)])
results = [branch.session.finish() for branch in branches]
```
