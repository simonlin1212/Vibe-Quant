# 从策略库跑到第一份报告

下载仓库后先双击 `启动.command`（macOS）或 `启动.bat`（Windows），也可运行 `python3 -m vibe_quant ui`。本机工作台启动后，在「策略库」搜索 VQ01，阅读筛选和留仓条件。单日合成演示适合核对某一天谁能入选。要看多次换仓，选择合成示例回测，在「回测报告」依次核对净值、成交和未成交。

Agent 可以直接跑同一模板。

```bash
python3 -m vibe_quant backtest --strategy 1 --data demo
```

确认输出标有 `source=synthetic`、`dataset=demo`。打开 `trades` 中的第一笔成交，记录 `signal_date`、`date`、`shares` 与 `fee`。回到「策略搭建」改变调仓频率，重新运行。两次调仓机会不同，实际换手可能相同。

从 [策略库](../strategies/README.md) 选一个编号。下面用 **VQ01 小盘均线回归**。所有命令从仓库根目录运行，使用 Python 3.9 或更高版本，无需 API Key。Windows 可将 `python3` 换成 `py -3`。

## 1　把这句话交给 Agent

> 读 AGENTS.md，运行 VQ01 的离线演示。用一张表告诉我股票为什么从 180 只变到 4 只，然后只改一个条件，把 990005 设为原持仓，解释谁会被替换。不要接入真实账户。

如果你自己运行，先读规则再算样本。

```bash
python3 -m vibe_quant show 1
python3 -m vibe_quant demo 1
```

| 计算步骤 | 剩余样本 | 如何核对 |
|---|---:|---|
| 初始合成样本 | 180 | 代码都以 99 开头 |
| 交易状态和上市时间 | 177 | 各去掉一条无成交、ST、上市不足的记录 |
| 流通市值从小到大 | 8 | 先定候选池，再算谁的乖离率最低 |
| 20 日乖离率从低到高 | 4 | 依次为 990001、990004、990007、990002 |

这里的 20 日乖离率是收盘价除以 20 日均价再减 1。样本里的 990001 为 −7%，表示收盘价低于该均价 7%。该数字不能说明接下来会涨多少。

## 2　只改一项，看看结果为什么变了

将合成输入保存到本地。以下命令用 macOS 或 Linux 的终端运行。在 Windows 上也可以让 Agent 用 UTF-8 保存第一条命令的标准输出。

```bash
mkdir -p local
python3 -m vibe_quant demo 1 --rows > local/case.json
python3 -m vibe_quant run 1 --input local/case.json --held 990005
```

990005 排名第五，但它已经在模拟持仓中，仍然处于保留前八名的范围。四个名额中有一个留给它，第四名 990002 退出。核对 `selected` 里的 `rank` 与 `retained`。这正是研究“重新建仓”和“已有持仓调整”时容易漏掉的差别。

## 3　换成真实的收盘数据

下面的九个代码只用于检验数据链路。它们构成一个小样本，没有代表性。用自己的研究范围替换代码后再运行。联网会向数据接口发送所选证券代码。

```bash
python3 -m vibe_quant fetch 1 --codes 600519,000001,600036,000858,600900,601318,600000,000333,600276
```

`fetch` 会读取 [A-Stock-Data](https://github.com/simonlin1212/a-stock-data) 收录的公开接口，核对交易日后进行筛选。先核对 `date`、`pool_size` 和 `eligible`，再看 `selected` 中的因子。整个结果可保存为 UTF-8 JSON，交给 `run --input` 在本地复算。合成输入的 `data_source` 必须保留为 `synthetic`。

缺字段、交易日未对齐或接口不可用时，命令会报告错误。按 [数据说明](data.md) 检查，禁止将示例填进真实样本。股票池太小或条件过严时可能没有候选，`cash_slots` 表示空出的名额。

## 4　把一天的信号和多年的曲线分开看

[打开这条策略的社区曲线](https://www.vibe-quant.com/community/?post=53)，分别看研究、验证和留出三段。网站记录了历史回测。这个练习的 `demo`、`fetch` 与 `run` 命令执行单次筛选。要观察跨日持仓、费用和回撤，运行 `python3 -m vibe_quant ui`，在策略搭建中选定一个有足够历史字段的数据集，再运行[本地回测](backtest.md)。

推荐再做一次[净值路径实验](lab.md)，观察终点相同的两条曲线为什么有不同的最大回撤。

## 5　把同一个问题带回社区

若要观察有明显差异的调仓实验，依次载入 [VQ03 月调仓](../examples/vq03-monthly.json) 和 [VQ03 周调仓](../examples/vq03-weekly.json)。在报告里查看交易、费用与回撤，复制讨论摘要。核对内容后打开 [VQ03 讨论](https://www.vibe-quant.com/community/?post=51)，说明自己只改了什么、从哪一天开始不同。工具不会自动发帖。
