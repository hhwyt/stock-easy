# stock-easy

用段永平、巴菲特、李录、芒格的方法看一家公司的 AI skill。装进 Claude Code 或 Codex 以后，一句话就能用，接 DeepSeek 等国产模型也能跑。估值脚本只用 Python 标准库，财务数据取自美国 SEC 的公开接口，不花钱。

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

| skill | 一句话用法 | 做什么 |
|---|---|---|
| **stock-valuation** 三口径估值 | 「给英伟达估个值」 | 用现金、利润、正常年三种口径各算一次每年能拿回多少钱，和国债收益率比，列成一张表 |
| **duan-yongping** 段永平 | 「用段永平的方法看看苹果」 | 不懂不做、商业模式、企业文化、毛估估未来现金流、机会成本、什么时候卖 |
| **buffett-lens** 巴菲特（独立项目） | 「用巴菲特 skill 评估可口可乐」 | 已移到独立项目 [buffett-lens](https://github.com/hhwyt/buffett-lens)：护城河、所有者盈余、管理层、安全边际，每次分析出一个可交互页面 |
| **li-lu** 李录 | 「用李录的方法看看比亚迪」 | 六条原则、像调查记者一样研究、本金永久损失的路径 |
| **munger** 芒格 | 「反过来想一下这笔投资」 | 先想怎么会失败，再看基础概率、激励、二阶效应、心理偏误 |
| **stock-evaluation** 四框架评估 | 「评估一下 Costco」 | 一张事实表 + 三口径估值 + 四个框架逐个过，出一份完整报告 |

## 三口径估值是什么

只看一个数容易被骗：高速增长的公司，利润好看，现金却压在存货和应收账款里；处在周期顶部的公司，最新一季的利润可能永远回不去。所以同一家公司算三遍：

- **现金口径**：过去 12 个月的经营现金流 − 资本开支 − 股权激励
- **利润口径**：过去 12 个月的净利润，扣掉投资收益等一次性项目
- **正常年口径**：正常年份的收入 × 正常净利率 × 现金转化率

增长或下滑很快的公司，再加一行「最新季度年化」。

每个口径都算出年化收益率、回本年数、每股价值，以及现价隐含的永续增长率，再和机会成本比（默认 5%，约等于美国 10 年期国债收益率）。三个口径都明显高于机会成本才算便宜；只有乐观的口径过关，就是「不明显便宜」。

示例（英伟达，假设中国收入归零，2026-11-20 收盘价；输入在 `skills/stock-valuation/examples/nvda-20261120.json`）：

| 口径 | 年现金（亿美元） | 年化收益率 | 比机会成本 | 回本年数 | 每股价值 | 现价 ÷ 价值 |
|---|---|---|---|---|---|---|
| 现金口径 | 1,117 | 3.7% | −1.3 个点 | 27 年 | 94 | 1.34 |
| 利润口径 | 1,625 | 5.4% | +0.4 个点 | 19 年 | 135 | 0.93 |
| 最新季度年化 | 2,344 | 7.8% | +2.8 个点 | 13 年 | 195 | 0.65 |
| 正常年（低） | 1,302 | 4.3% | −0.7 个点 | 23 年 | 109 | 1.15 |
| 正常年（高） | 1,459 | 4.8% | −0.2 个点 | 21 年 | 122 | 1.03 |

## 安装

把下面这段话整段复制发给你的 AI（Claude Code、Codex，或者接了 DeepSeek 的 Codex 都行），它会自己装好：

```text
帮我安装 stock-easy 这套 skill（段永平、李录、芒格的投资框架、三口径估值和四框架评估）：https://github.com/hhwyt/stock-easy

1. 检查电脑上有没有 Python 3.8 以上，没有先帮我装上。
2. 把仓库下载到一个临时文件夹：git clone --depth 1 https://github.com/hhwyt/stock-easy.git 。没有 git 就下载 https://github.com/hhwyt/stock-easy/archive/refs/heads/main.zip 解压。
3. 把仓库 skills 文件夹里的五个文件夹复制到 ~/.claude/skills/ 和 ~/.agents/skills/ 下面；~/.codex/skills 存在的话也复制一份。已经有同名文件夹的，先问我要不要覆盖。
4. 运行 python3 ~/.claude/skills/stock-valuation/scripts/three_lens.py ~/.claude/skills/stock-valuation/examples/nvda-20261120.json（Windows 用 python），能打印出一张估值表就说明装好了，然后删掉临时文件夹。
5. 告诉我装好了，提醒我重开一次 Claude Code 或 Codex，并用一句话说明五个 skill 各怎么用。
```

巴菲特框架在独立项目 [buffett-lens](https://github.com/hhwyt/buffett-lens)，需要的话按它的 README 单独安装。

## 价格从哪来

- **有盈透（IBKR）账户**：开着 IB Gateway 或 TWS 并登录，脚本会只读地取收盘价，不碰你的账户和持仓。端口不是 4001 的，加 `--ib-port`。
- **没有 IBKR**：自己核对一个收盘价，告诉 AI，或者命令行加 `--price 125.53`。

不从网页搜索结果里抄价格，那常常是盘中价或旧价。

## 不用 AI，直接命令行跑

```bash
# 1. 取数（财务来自 SEC，价格来自 IB 或 --price）
export SEC_USER_AGENT="你的名字 你的邮箱"   # SEC 要求请求带联系方式
python3 ~/.claude/skills/stock-valuation/scripts/fetch_inputs.py NVDA nvda.json --price 125.53

# 2. 打开 nvda.json，把 draft_inputs 复制成 inputs，填上判断字段（净利率区间、现金转化率等）

# 3. 出表
python3 ~/.claude/skills/stock-valuation/scripts/three_lens.py nvda.json
```

Windows 上把 `python3` 换成 `python`。研究笔记默认存在 `~/stock-research`，设环境变量 `STOCK_EASY_HOME` 可以换地方。

## 限制

- 自动取财务只支持在美国 SEC 申报 10-K / 10-Q 的公司。港股、A 股和用 20-F 申报的公司，要让 AI 从年报里手工取。
- 公司发了新财报、但 SEC 数据还没更新时，AI 会用财报新闻稿手工补上最新一季。
- 正常年收入、净利率、现金转化率是判断，不是数据。AI 会给出理由，你应该自己看一遍。

## 免责声明

这些 skill 产出的是用公开投资框架做的研究讨论，不是投资建议；作者和 AI 都不是持牌投资顾问。框架内容是对段永平、巴菲特、李录、芒格公开言论的转述归纳，原话以各自出处为准。任何买卖决定由你自己做出并承担后果。

## 卸载

删掉 `~/.claude/skills/`、`~/.agents/skills/`、`~/.codex/skills/` 下面的 stock-valuation、duan-yongping、li-lu、munger、stock-evaluation 五个文件夹。

buffett-lens 是独立项目，按它的 README 卸载。
