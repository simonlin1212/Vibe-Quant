<p align="center"><b>简体中文</b> | <a href="README_en.md">English</a> | <a href="README_ko.md">한국어</a></p>
<h1 align="center">Vibe-Quant</h1>
<p align="center">
  <b>下载 Vibe-Quant，让你的 AI Agent 成为你的量化研究员。</b><br>
  V1.4 · A 股与 ETF 研究 · 离线演示 · 数据清洗 · 多因子选股 · 日频回测 · 社区复盘
</p>
<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Personal%20Use%20Only-1778B6.svg" alt="仅限个人非商业使用"></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3572A5.svg" alt="Python 3.9+">
  <a href="https://github.com/simonlin1212/Vibe-Quant/stargazers"><img src="https://img.shields.io/badge/Star_on-GitHub-24292F.svg" alt="Star on GitHub"></a>
  <a href="strategies/README.md"><img src="https://img.shields.io/badge/strategies-42-008D83.svg" alt="42 条策略"></a>
  <a href="docs/backtest.md"><img src="https://img.shields.io/badge/factors-66-007B74.svg" alt="66 个因子"></a>
</p>
<p align="center">
  <a href="https://www.vibe-quant.com/"><b>官网</b></a> · <a href="https://www.vibe-quant.com/community/"><b>策略社区</b></a><br>
  <a href="#功能一览">功能一览</a> · <a href="#快速开始">快速开始</a> · <a href="#ai-agent">AI Agent</a> · <a href="#策略实验">策略实验</a> · <a href="#历史数据">历史数据</a> · <a href="#社区复盘">社区复盘</a> · <a href="#参与开发">参与开发</a> · <a href="CHANGELOG.md">更新日志</a>
</p>

<p align="center">
  <a href="https://www.vibe-quant.com/"><img src="assets/home.gif" width="100%" alt="点击查看 Vibe-Quant 官网动画，红绿 K 线环绕 3D 星球"></a>
</p>

## 功能一览

**Vibe-Quant 是一套 AI Agent 可以直接使用的本地 A 股回测系统。** 把这个仓库交给 Codex、Claude Code 或 WorkBuddy，说出你的选股思路。Agent 会帮你把想法写成规则、运行回测并解读结果。你也可以直接在浏览器里调整参数、查看图表，全程不用写代码。

| 工作台页面 | 你可以做什么 |
|---|---|
| **数据中心** | 获取 A 股和 ETF 公开日线，或导入自己的 CSV，更新行情，查看数据清洗报告。 |
| **策略库** | 内置[8 类 42 条公开策略](strategies/README.md)，涵盖小市值、红利低波、ETF 轮动等方向。选一条查看规则，直接回测或复制任务给 Agent。 |
| **因子库** | 查阅 **66 个内置因子**的公式和所需交易日数，确认当前数据支持哪些因子。 |
| **策略搭建** | 选择股票池和行业，组合筛选条件，设置因子权重、持股数量、资金分配、调仓频率和交易费用。 |
| **回测报告** | 对比策略与基准的净值曲线，查看最大回撤、卡玛比率、换手、平均现金占比和月度收益，检查历史持仓、每笔成交和未成交原因。 |

**把这段话发给 Agent，试跑一次回测**

> 用仓库自带的合成数据，离线回测红利低波策略（VQ03）。只改变调仓频率，把每月调仓和每周调仓的累计收益、最大回撤、成交笔数和总费用放在一张表里。

![Vibe-Quant 本机工作台，净值、回撤和月度收益均来自虚构行情](assets/workbench.png)

## 快速开始

需要 **Python 3.9 或以上版本**。本机程序只用 Python 标准库，下载后可离线体验，无需注册或配置模型密钥。

工作台首次打开时跟随浏览器语言。可在右上角选择 **简体中文 / English / 한국어**，浏览器会记住选择。切换时保留当前参数和回测结果。命令行提示、独立策略文档和社区原帖仍以中文为主。

1. 在 GitHub 选择 **Code → Download ZIP** 并解压，或克隆仓库。
2. macOS 双击 `启动.command`，Windows 双击 `启动.bat`。也可以在包含 `vibe_quant` 的目录执行下面的命令。

```bash
python3 -m vibe_quant ui
```

Windows 可把示例中的 `python3` 换成 `py -3`。默认地址是 [127.0.0.1:8765](http://127.0.0.1:8765/)。使用时保留终端，结束时按 Ctrl+C。

**跑出第一笔成交。** 在顶部选择「合成示例」，打开「策略库」，在搜索框只输入 `VQ01`，选中「小盘均线回归」，再点击「用当前数据回测」。等计算完成，打开「回测报告」→「持仓与成交」→「成交」。保持默认参数，第一行应与下表一致。

| 信号日 | 模拟成交日 | 虚构代码 | 方向 | 股数 | 成交价（元） | 费用（元） |
|---|---|---|---|---:|---:|---:|
| 2021-12-27 | 2021-12-28 | 990005 | 买入 | 2,800 | 8.76 | 7.36 |

信号来自前一交易日收盘数据，模拟成交发生在下一交易日开盘。想知道某只股票为什么没有买到，切换到「未成交」查看原因。[入门练习](docs/start.md) · [成交和估值规则](docs/backtest.md)

## AI Agent

[Agent 接入说明](AGENTS.md) · [主技能](SKILL.md) · [Claude Code 入口](CLAUDE.md) · [本机接口](docs/api.md) · [数据来源](docs/data.md)

在 Codex、Claude Code 或 WorkBuddy 中打开仓库，复制下面的任务。浏览器、命令行和 Agent 都调用同一个回测引擎。

> 先读 AGENTS.md。只用合成数据，离线运行 VQ01 的单日筛选和历史回测。把 990005 设为单日筛选的原持仓，解释哪些股票入选、谁被替换。再从历史回测里核对第一笔交易的信号日、成交日和费用。分开说明两份样本，用中文回答，附上对应的社区讨论链接。不要联网或下单。

[6 个 Agent 任务](AGENTS.md)涵盖[策略构建](skills/strategy-builder/SKILL.md)、[策略复核](skills/strategy-review/SKILL.md)、[回测解读](skills/backtest-analysis/SKILL.md)、[参数对照](skills/strategy-optimizer/SKILL.md)、[成交量复盘](skills/daily-review/SKILL.md)和[因子研究](skills/factor-research/SKILL.md)。也可以从命令行逐步复算。

```bash
python3 -m vibe_quant show 1
python3 -m vibe_quant demo 1
python3 -m vibe_quant backtest --strategy 1 --data demo
```

`show` 列出规则、字段和讨论链接。`demo` 用 180 只虚构股票模拟一个收盘日，VQ42 换成 13 只虚构 ETF。`backtest` 使用另一份含 30 只虚构股票、8 只虚构 ETF、780 个模拟工作日的数据，按所选区间计算组合表现。两份样本各自生成，即使代码相同也不能跨样本追踪同一持仓。

## 策略实验

[42 条公开策略](strategies/README.md)分为量价信号、小市值、红利策略、低波与风控、低估值、多因子组合、质量成长、ETF 轮动八类。每张卡都有股票池、筛选和排名规则、仓位、调仓条件、运行命令，以及社区讨论或规则出处。

| 研究问题 | 从哪条策略开始 | 去哪里看历史研究 |
|---|---|---|
| 原持仓怎样改变入选名单？ | [VQ01 小盘均线回归](strategies/VQ01.md) | [留仓规则](https://www.vibe-quant.com/community/?post=53) |
| 调仓更频繁会多付多少费用？ | [VQ03 月频红利低波](strategies/VQ03.md) | [红利与波动](https://www.vibe-quant.com/community/?post=51) |
| 盈利收益率和账面市值比如何合并排名？ | [VQ06 价值 EP + BP](strategies/VQ06.md) | [价值组合](https://www.vibe-quant.com/community/?post=48) |
| 选出 3 只 ETF 后，各买多少？ | [VQ42 13 只 ETF 月度动量轮动](strategies/VQ42.md) | [规则出处](https://www.joinquant.com/post/47208) |

![策略库中的选股条件、数据要求、历史区间和社区入口](assets/library.png)

### VQ01 · 为什么第 5 名能留下

在 macOS 或 Linux 终端保存单日样本，再让第 5 名成为原持仓。Windows 用户可让 Agent 将第一条 Python 命令的输出保存为 UTF-8 文件。运行前确认 `local/case.json` 尚不存在，避免覆盖原文件。

```bash
mkdir -p local
python3 -m vibe_quant demo 1 --rows > local/case.json
python3 -m vibe_quant run 1 --input local/case.json --held 990005
```

180 只股票中有 177 只通过初筛。系统选出流通市值最小的 8 只，再按 20 日均线乖离率从低到高排序。空仓起步时，第 4 名 `990002` 入选。如果已持有第 5 名 `990005`，它仍在前 8 名的保留范围内，会占用 4 个名额中的一个，`990002` 因而落选。可在 `selected` 中核对 `rank` 和 `retained`。

### VQ03 · 每周换仓会多花多少钱

在「策略搭建」中用「载入 JSON」依次打开[月调仓](examples/vq03-monthly.json)和[周调仓](examples/vq03-weekly.json)，每次载入后点「运行回测」。也可以直接运行下面两条命令。两份配置只有 `frequency` 不同。

```bash
python3 -m vibe_quant backtest --config examples/vq03-monthly.json
python3 -m vibe_quant backtest --config examples/vq03-weekly.json
```

| 合成样本区间 | 调仓周期 | 调仓机会 | 实际模拟成交 | 费用合计（元） |
|---|---|---:|---:|---:|
| 2022-01-03 至 2022-12-28 | 每月 | 12 | 18 | 102.26 |
| 2022-01-03 至 2022-12-28 | 每周 | 52 | 36 | 214.27 |

这次周调仓多花了 **112.01 元**。调仓日可以沿用原持仓，也可以发生多笔买卖。比较两份报告中首次出现不同持仓的日期，就能看到费用从哪里开始分化。

每周调仓还可以指定星期几选股。只把 `frequency` 改成 `weekly-wed`，成交 36 笔、费用 214.00 元。改成 `weekly-thu`，成交 42 笔、费用 251.79 元。换一天结果就明显变化的规则，要先怀疑是不是碰巧。

还有几项设置会影响结果，股票策略默认都不启用。

| 设置 | 作用 |
|---|---|
| `"sizing": "picks"` | 选出的股票不够时，按实际选出的只数等分资金。默认把空出的名额留作现金 |
| `"retry_sells": true` | 因跌停、停牌没清掉的股票，每个交易日接着卖。默认等到下次调仓 |
| `"sizing": "epo"` | 只用于 ETF 策略，按近 1199 个日收益算出每只的仓位。VQ42 默认就是这一项 |
| `"industries": ["示例软件"]` | 自定义策略只选这些行业，「示例软件」是合成示例里的行业名。换成真实行情时，数据要自带逐日行业，公开接口取的日线没有这一列 |

月调仓那份配置加上 `"sizing": "picks"` 后，平均现金占比从 69.7% 降到 6.8%，累计收益从 3.38% 升到 13.95%，最大回撤也从 8.29% 扩大到 24.83%。[设置说明](docs/backtest.md) · [更多实验](docs/lab.md) · [视频配套练习](videos/README.md)

### VQ42 · 每月从 13 只 ETF 里拿 3 只

每月第一个交易日，从 13 只跨资产 ETF 里挑出近 34 个交易日涨得又快又稳的 3 只，再用 EPO（一种把平均收益、波动和相关性一起考虑的分配方法）决定各买多少。规则来自聚宽社区公开帖[《多品种ETF动量轮动+EPO优化》](https://www.joinquant.com/post/47208)，代码按规则重新写。

```bash
python3 -m vibe_quant backtest --strategy 42 --data demo
```

合成示例里的 ETF 是虚构的，用来核对流程。下面是用真实日线做的历史回测，不是实盘，时间从 2019-08-30 到 2026-12-21，已扣每边万分之十的成本。这条没有研究段。

| 组合 | 年化收益 | 最大回撤 |
|---|---:|---:|
| VQ42 | 28.06% | 29.87% |
| 同样 13 只平均拿着 | 7.34% | 32.76% |
| 沪深300 ETF | 2.49% | 42.12% |

**这个成绩要打折扣看。** 13 只 ETF 是回头挑的，规则不变、换成当时全部 ETF，2013-10-31 至 2026-11-13 年化是 10.9%，最大回撤 61.1%。净赚的钱里有 52.5% 来自通信 ETF 一只。不算 2025 年，累计收益从 510.0% 降到 237%。[完整规则、取数命令和分段成绩](strategies/VQ42.md)

## 历史数据

用内置的合成数据可以离线跑通全部策略。换成真实行情时，先对照策略卡检查股票池、日期范围和所需字段，再到「数据中心」查看清洗报告。

| 数据入口 | 适合做什么 | 使用前要核对什么 |
|---|---|---|
| 合成示例 | 离线运行全部 42 条模板 | 股票、ETF 和行情均为虚构，仅用于演示 |
| [A-Stock-Data](https://github.com/simonlin1212/a-stock-data) 公开日线 | 每次请求 1–20 只沪深 A 股或 ETF、120–640 个交易日，只取 ETF 时最多 3200 个 | 实际覆盖可能更短，历史 ST 状态、市值和财务字段可能缺失 |
| [本机 CSV](docs/history.md) | 按代码和日期合并数据、补历史字段、行业和自定义因子 | 仅使用信号日当时已知的数据，不能用今天的快照补过去 |
| [单日筛选](docs/data.md) | `fetch` 可直取 15 条策略的单日字段，另 26 条需补充字段。VQ42 只用历史日线，不做单日取数 | 单日字段齐全无法保证整段历史齐全 |

**以下取数命令会联网。** 所选代码会发送给公开行情接口，示例代码仅用于测试。仓库提供取数和清洗程序，真实行情由你在本机获取。数据和保存的策略默认存放在 `~/.vibe-quant`。

```bash
python3 -m vibe_quant data list
python3 -m vibe_quant data fetch --codes 600519,000001,600036 --count 360
```

用返回的 `dataset.id` 替换 `DATASET_ID`。[价量示例](examples/price-volume.json)明确关闭了 ST 过滤。要剔除风险警示股票，先补齐逐日状态并开启该条件。导出时请指定尚不存在的文件名。

```bash
python3 -m vibe_quant backtest --config examples/price-volume.json --data DATASET_ID
python3 -m vibe_quant data export --dataset DATASET_ID --out cleaned.csv
```

复算时保留原数据集和「导出配置」生成的 JSON。配置内含本机数据集编号，不含行情。CSV 可用于检查明细，未必保留完整交易日历。[字段与单位](docs/factors.md) · [命令行和本机接口](docs/api.md)

## 社区复盘

在「回测报告」点击「复制讨论摘要」，核对后打开「社区原帖」。例如，复盘 VQ03 时可以问「周调仓有 52 次机会，只成交了 36 笔。哪些调仓日沿用了原持仓？」 附上区间、唯一改动和观察日期，其他人就能跟着检查。

[策略社区](https://www.vibe-quant.com/community/)可直接浏览，登录后可发帖和回复。工作台不会自动发帖或上传持仓。分享前请去掉账户、持仓明细、本机路径和数据集编号。[量化入门](https://www.vibe-quant.com/learn/) · [互动复盘](https://www.vibe-quant.com/agents/)

## 参与开发

| 想核对的环节 | 源码 |
|---|---|
| 数据获取和清洗 | [历史日线](vibe_quant/history.py) · [导入导出](vibe_quant/data_io.py) |
| 策略和因子 | [策略参数](vibe_quant/catalog.json) · [筛选与排名](vibe_quant/rules.py) · [指标计算](vibe_quant/indicators.py) |
| 回测与交易记录 | [信号与报告](vibe_quant/backtest.py) · [成交与费用](vibe_quant/execution.py) |
| 本机应用 | [网页](vibe_quant/ui/) · [本机服务](vibe_quant/server.py) |

提交改动前，请在仓库根目录运行[离线测试](tests/)。反馈问题时附上可用合成数据重复的最短步骤，详见[贡献指南](CONTRIBUTING.md)。

```bash
python3 -m unittest discover -s tests
```

## 更新日志

版本变化见 [CHANGELOG.md](CHANGELOG.md)。

## 免责声明

本项目用于研究和模拟，不连接券商或执行实盘交易，不提供投资建议。组合和基准使用未复权价格估值，股票的现金分红和送转需另行核算。ETF 的份额折算和分红按复权比例计入，分红视为按除权后的价格再投，不收费。

VQ01 至 VQ41 是社区从 60 条历史测试中选出的，研究、验证和留出三段年化收益均为正。留出段参与了筛选，存在选择偏差，无法再作独立验证。VQ42 不在这批研究里，它没有研究段，标的也是回头挑的。本机合成演示只用于核对规则。历史和模拟结果均不代表未来收益。

## 许可证

本版本采用自定义的 [Vibe-Quant 个人非商业使用许可 1.0](LICENSE)。

- **个人可以免费使用。** 你可以借助 AI Agent 学习、修改代码、回测，并用自己的资金做投资决策。个人投资获利本身不算商用。欢迎免费分享自己的研究结论和回测摘要。
- **未经另行书面授权，不得商用。** 禁止企业或机构内部使用、代客理财、转售软件、搭建对外服务或出售交易信号。修改版同样受限。

复制、Fork 和分享的具体条件见 [LICENSE](LICENSE)。如需其他用途的授权，请联系下方邮箱。

**作者：** Simon 林 · X [@linsizhen](https://x.com/linsizhen) · 邮箱：[simonlin0423@gmail.com](mailto:simonlin0423@gmail.com)
