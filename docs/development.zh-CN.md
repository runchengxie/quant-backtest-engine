# 开发与网站构建

[English](development.md)

构建、环境、缓存和结果放在检出目录之外。Rust 要求 1.99.0+，NautilusTrader 固定为 0.66.0。网站现在由 Astro 统一生成：参考文档与互动教学共享页面框架、语言切换和同一个发布产物。

## 引擎检查

执行 `cargo fmt --all --check`、`cargo clippy --locked --all-targets -- -D warnings`、`cargo test --locked`、`cargo run --locked -- run tests/fixtures/roundtrip.json`，以及 `python -m unittest scripts.verify.test_reusable_ownership -v`、`python scripts/verify/check_reusable_ownership.py` 和 `git diff --check`。将 `CARGO_TARGET_DIR` 指向外部任务目录。这些检查覆盖实现与合成案例，冲击参数校准和完整交易所行为需独立验收。

## Astro 网站

使用 Node 26.13.0、npm 12.2.2 和已提交的前端锁。Python 3.13 准备可信文章内容与引擎产出的教学证据，整站由 Astro 渲染，金融结果由引擎计算。正式构建不安装或运行 MkDocs。保留固定版本的 Python-Markdown / PyMdown，是为了兼容已有 Markdown 方言和精确的旧标题锚点；所有 HTML 路由、页面布局及最终生成均由 Astro 负责。

在外部环境用 `uv pip sync --require-hashes` 安装 `docs/requirements/docs.lock` 和 `learning.lock`。前端依赖按不变的 `apps/docs/package-lock.json` 安装到任务独占目录，再把 `node_modules` 链接到 `apps/docs/`；Astro 生成文件和缓存也放在外部，不能与其他并行任务共用可写缓存。

在仓库根目录运行以下命令。每次构建都要使用新的输入和输出目录。完整检查见[英文指南](development.md)。

```sh
export PYTHON="$TASK_DATA/docs-env/bin/python"
export SITE_INPUT_DIR="$TASK_DATA/reference-input"
export ASTRO_OUT_DIR="$TASK_DATA/site-astro"
export ASTRO_CACHE_DIR="$TASK_DATA/astro-cache"
node scripts/build/frontend_security.cjs patch apps/docs
node --test scripts/build/test_frontend_security.cjs
"$PYTHON" -m unittest discover -s scripts/build -p 'test_method_*.py'
"$PYTHON" scripts/build/prepare_reference.py --output "$SITE_INPUT_DIR"
npm --prefix apps/docs run build
"$PYTHON" scripts/build/assemble_site.py --astro "$ASTRO_OUT_DIR" --learning docs/assets/learning --routes docs/site/route-ownership.json --output "$TASK_DATA/site-assembled"
"$PYTHON" scripts/verify/check_docs.py --site-dir "$TASK_DATA/site-assembled"
"$PYTHON" scripts/verify/check_assembled_site.py --site-dir "$TASK_DATA/site-assembled" --base /quant-backtest-engine/ --legacy docs/site/legacy-route-anchors.json
SITE_DIR="$TASK_DATA/site-assembled" SITE_BASE=/quant-backtest-engine/ BROWSER_OUTPUT_DIR="$TASK_DATA/browser" npm --prefix apps/docs run test:e2e
```

源码发生变化后要重新准备输入，再构建；旧内容凭据不能混用。验收还包括 `test_method_*`、`test_prepare_reference`、路由/首页/组装/学习资产测试、教学资产校验、`npm run check`、`npm run test:unit`、旧回放与 DOM 测试。DOM 工具使用单独锁定的 `scripts/build/method-tests` 环境及 `NODE_PATH`。浏览器安装锁定 Playwright Chromium，或通过 `CHROME_EXECUTABLE` 使用兼容的本机浏览器。测试服务器只在已分配的本地端口运行并记录实际构建产物，无需长期预览服务。

## 阅读与交互

首页对比同一清仓目标在 `normal`、`thin` 和 `locked` 三种行情下的结果。数据取自 `apps/docs/src/data/exit-lab.json` 中的 `sell` 记录，由 `scripts/build/exit_lab.py` 调用 Python 分钟级模拟器生成。第一天开始时账户持有 1,000 股和 45 元现金。示例设定北京时间 09:31 起允许成交，窗口内后续两条行情出现在 09:36 和 09:39。时间线按事件顺序排列，间隔没有按时长缩放。

点击交易日或使用方向键切换。起点表示初始委托量，后续各点表示每天结束时的持股数。连线和斜线用于对比，不能据此推断日内轨迹或成交概率。现金和总资产直接读取模拟结果。原生单选控件允许读者关闭脚本后查阅全部五张表。示例下方的链接打开完整卖出回放。修改数据、结论或图表时，随整站验证运行 `apps/docs/tests/e2e/exit-comparison.spec.ts`。

八个基础说明页都以一个大白话问题和一个联动主图开始。完整数值、来源及所有表格放在原生可展开区域，学习和实验旧地址都继续可用。参考文档搜索、旧 URL、锚点和下载保留。默认英文，中文对照和显式语言偏好沿用既有路由与存储约定。主图在屏幕内自动循环，暂停按钮随时可用。系统开启减少动态效果时，读者用按钮逐步查看。禁用 JavaScript 时仍能展开完整记录表格。

浏览器回放引擎产出的合成证据，并将记录值映射为图形。账户由原执行器记账，未知值保留为未知，确定情景按给定假设展示。机会损失单独报告，现金手续费按原规则扣款。永久冲击系数采用模型假设，最优性结论限定在已验证的有限候选范围。通用非凸问题与 HJB 全局解需另行证明，示例订单直接由调用方给定。

视觉与讲解方式参考 [Distill 的互动优化文章](https://distill.pub/2017/momentum/)及 [Seeing Theory](https://github.com/seeingtheory/Seeing-Theory)，没有复制其代码或图形资产。[Astro 内容组织](https://docs.astro.build/en/guides/content-collections/)和 [Starlight 自定义页面](https://starlight.astro.build/guides/pages/)用于理解参考阅读与实验页面的分工，没有增加 Starlight 依赖。

## 发布与来源

唯一发布入口为 `.github/workflows/docs.yml`。PR 验证但不发布，合并后的 main 只上传组装好的 Astro 产物到 GitHub Pages。`site-build.json` 绑定实际源码、锁、输入清单及最终文件字节；陈旧片段会被拒绝。保留原教学 PR19 提交 `4820af3b82940e7697cb8c92154315b1d59ee23d` 的来源记录，不提交生成后的网站，也不因换渲染器重写金融样例的身份。

旧双渲染器和片段提取函数保留作历史测试工具，当前构建由 Astro 独立完成。许可原文与署名见[第三方说明](third-party-notices.zh-CN.md)、`LICENSE`、`COPYING`。

[网页构建依赖安全缓解](frontend-security.zh-CN.md)：全新安装后先应用补丁，再运行 Astro 和受验证的审计门禁。

主图进入屏幕后自动循环。手动换情景或调速度时，演示停在当前记录。上一步和下一步也会暂停。滚出主图或切到其他标签页后，需要按播放继续。系统开启减少动态效果时，使用手动步进。播放节奏用于阅读，事件时间和完整数值保留在原记录里。

图和控制条的间距参考了 [Red Blob Games](https://www.redblobgames.com/pathfinding/a-star/introduction.html) 与 [Bartosz Ciechanowski](https://ciechanow.ski/mechanical-watch/)。正文使用本机中文无衬线字体，图中数字对齐。页面运行时无需下载外部字体或插画。

机制首页与图表参考 quant-workspace-standards（参考版本 `e63f5d7`）的字体、细线和编号流程节点。每项机制旁保留实现范围，交互实验继续使用原始记录，旧链接保持可用。

记录图参考 [Observable Plot](https://observablehq.com/plot/) 的坐标与比较布局，以及 [Motion Canvas](https://motioncanvas.io/docs/) 的分步讲解节奏，没有增加运行时依赖。多路径按原始比较映射对齐，并核对时钟、阶段和币种。切换路径与步骤会同时暂停。时钟保留纳秒小数，ISO 时刻显示时明确标注上海时间。动画只改变图形，账户数值与前后状态始终来自记录。机制总览和底下的八个演示使用不同的导航层级。


新事件接口使用 `rust.nautilus.depth`，覆盖单证券多档盘口和账户反馈。输入、时钟与验收范围见[原生事件级深度回放](product/execution-fidelity.zh-CN.md#native-event-depth-profile)。原有会话命令沿用原行为。

新增原生事件执行走 Rust，网站使用 TypeScript、TSX 和 Astro。Python 继续承担 SDK 校验、产品编排、研究接口和已有财务实现。财务模块按批迁移，每批核对金额运算与检查点兼容性。

## 工作区目录 {#workspace-layout}

根目录的 Cargo 清单默认选择 `packages/engine`，常用 Cargo 命令仍从仓库根目录运行。
独立的 PyO3 扩展在 `packages/microstructure-native`，保留自己的锁文件和构建入口。

```text
apps/docs/                       Astro 网站
packages/engine/src/             Rust 引擎
packages/core/src/               Python 财务库
packages/python-sdk/src/         Python 客户端
packages/microstructure-native/  可选 PyO3 扩展
tests/fixtures/                  共用合成输入
tests/acceptance/                跨包安装验收
scripts/build/                  网站和样例准备
scripts/verify/                 校验与诊断
scripts/release/                打包与性能工具
```

每个包保存自己的测试和调用示例。Python 包保留各自的构建清单，Core 继续使用原有数值依赖锁。
SDK 仍可在 Python 3.11 单独安装。历史证据中的路径通过 `workspace-layout.json` 对应到新位置，
路径解析始终限制在仓库内。

历史导出器保留原始字节。复现机制样例时，在登记的完整依赖环境里运行
`scripts/build/reproduce_method_fixtures.py --engine "$REGISTERED_ENGINE" --output "$TASK_DATA/method.json"`。
机会成本样例加上 `--kind opportunity`，省略 `--engine`。
包装入口会在仓库外新建临时目录，按旧布局摆放核对过的源码与输入，再调用原导出器。
公开样例与所有者锁保留原始内容。旧 MkDocs 配置归档在 `docs/site/legacy-mkdocs.yml`，当前网站由 Astro 生成。

检查点继续绑定完整源码和依赖文件。目录迁移的恢复对照保留了同一数值环境，只重新安装迁移前后的 SDK 与 Core 包。
另建环境可能改变依赖文件哈希，即使版本号相同，也需要重新核对恢复条件。

## 核对上游更新

Dependabot 每周检查根 Cargo 工作区和 GitHub Actions。查看 NautilusTrader
发行说明，并确认清单与锁文件中的直接依赖 `nautilus-*` crate 同步升级。
如果 Dependabot 无法同时解析这些固定版本，用同一个 PR 升级这组 crate。

通过 CI 的 Rust 回归测试、安装后的 L2 深度验收和合成样例报告检查成交、
撤单、手续费、现金和持仓。与目标分支的财务输出对照，合并前在 PR 中解释
每项预期差异。
