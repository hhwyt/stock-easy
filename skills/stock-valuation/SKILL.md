---
name: stock-valuation
description: 给一家美股上市公司做「三口径毛估估」：现金口径（TTM 经营现金流 − 资本开支 − 股权激励）、利润口径（TTM 扣非净利润）、正常年口径（正常年收入 × 正常净利率 × 现金转化率），必要时加「最新季度年化」。按机会成本（默认 5%，约等于美国 10 年期国债）算出年化收益率、回本年数、每股价值、现价隐含增长，列成一张表。价格从本机 IB Gateway 取或由用户提供，财务从 SEC XBRL 取。用户说「估值 / 估一下 X 值多少 / 按现金和利润估一把 / 毛估估 / 三口径 / /stock-valuation」时使用；duan-yongping、buffett-lens (separate repo: https://github.com/hhwyt/buffett-lens; if not installed, skip the Buffett framework and say so)、stock-evaluation 里需要估值的那一步也用这个。
---

# 三口径估值

同一家公司用三种「每年能拿回多少钱」的口径各算一次，看结论是否一致。三个口径都明显好于机会成本，才算便宜；只有乐观口径过关，就是「不明显便宜」。

> 产出的是研究讨论，不是投资建议；分析者不是持牌顾问。不替用户下单、换汇、转账。

## 0. 预检（不过就停，说清缺什么）
1. **标的**：公司名 + 代码。说股票一律写「公司名（代码）」。
2. **价格来源**：
   - 优先本机 IB Gateway 或 TWS：先运行 `lsof -nP -iTCP:4001 -sTCP:LISTEN`（Windows 用 `netstat -ano | findstr 4001`），有监听再取价，端口不同就传 `--ib-port`。
   - 没有 IB，就请用户给一个自己核对过的收盘价和日期，用 `--price` 传入，在表头注明来源。
   - 不从网页搜索结果里抄价格：网页价格常常是盘中价或旧价。
   - 「昨天收盘」按用户本机 `date` 的日期判断。
3. **SEC 能取到财务**：只有在美国上市、用 10-K / 10-Q 申报的公司才有 XBRL。港股、A 股、用 20-F 申报的公司，财务要从年报手工取，并在表下注明。
4. **财报时效**：查公司最近一次财报日期。新财报已发布但 10-Q 还没进 XBRL 时，用 8-K 新闻稿手工补 TTM（新 TTM = 原 TTM + 新季度 − 去年同季度），在 `notes` 里写明。

## 1. 取数
研究目录：环境变量 `STOCK_EASY_HOME`，默认 `~/stock-research`。

```bash
python3 -I ~/.claude/skills/stock-valuation/scripts/fetch_inputs.py <TICKER> "$STOCK_EASY_HOME/research/<ticker小写>/valuation-inputs-<YYYYMMDD>.json" [--price 收盘价]
```

输出 JSON 里有三部分：
- `draft_inputs`：数据字段，脚本已填好。
- `reference_5y`：过去 5 个财年的净利率和现金转化率，作参考。
- `sec`：原始数据。

## 2. 判断字段
这些由分析者填进同一个 JSON 的 `inputs`，每个判断在 `notes` 里写一句理由。

- **haircut**：所有口径同时砍掉的比例，比如「某地区收入归零」。用户给了数字就直接用。
- **扣非 `one_off_adjustment`**：扣掉投资收益、出售业务收益、一次性减值、税务一次性项目。判断方法：净利润明显偏离「营业利润 × (1 − 税率)」时，差额多半是一次性项目。
- **run_rate_lens**：只在最新季度年化和 TTM 相差 30% 以上时填（高速增长或急速下滑），写清用的是哪个季度或哪份指引。
- **normal_lens**：
  - 正常年收入：不用顶点季度。周期公司取一个周期的平均；稳定增长的公司取 TTM。
  - 正常净利率：给一个低值、一个高值。参考 `reference_5y` 的区间；利润率在顶部时，要留出被竞争挤压的余地。
  - 现金转化率：参考 5 年历史 Σ(经营现金流 − 资本开支 − 股权激励) ÷ Σ净利润。
    - 高速增长期，钱会压在应收账款和存货里，历史值偏低，可以往 90%–100% 调，要写理由。
    - 公司没有高速增长，现金却长期明显少于利润，这本身就是警讯，要单独指出。
- **口径约定**：利润口径不再扣股权激励，GAAP 已经把它算作费用；现金口径要扣，因为经营现金流把它加回去了。

## 3. 出表
```bash
python3 -I ~/.claude/skills/stock-valuation/scripts/three_lens.py <inputs.json>
```

- 每股价值 = 年现金 ÷ 机会成本 + 净现金。
- 收益率、回本年数、隐含增长都按「市值 − 净现金」算。
- 机会成本默认 5%，用户给了别的数字就用用户的。

## 4. 解读（写在表下面，三到五句）
- **三个口径都明显高于机会成本**：便宜。
- **只有利润口径或年化口径过关**：不明显便宜。要说清现金为什么比利润少，是下面哪一种：
  - 增长把钱压在了营运资金里，增长放缓后会收回来；
  - 钱收不回来、货卖不掉，利润本身有水分。
- **都不过**：贵。说清现价隐含了多高的永续增长，这个增长合不合理。
- 再看两件事：
  - 应收账款和存货周转天数的变化；
  - 有没有正在进行的会计调查或审计问题。会计数字不可信时，以现金口径为准。

## 5. 交付
- 把表、解读和 `notes` 存到 `$STOCK_EASY_HOME/research/<ticker小写>/valuation-<YYYYMMDD>.md`，inputs JSON 放在同一个目录。下次改个数字直接重跑。
- 回复用户的顺序：一句结论、表、解读、来源链接、免责声明。
- 估值只是一部分。生意好不好、看不看得懂、管理层怎样，交给 duan-yongping、buffett-lens (separate repo: https://github.com/hhwyt/buffett-lens; if not installed, skip the Buffett framework and say so)、li-lu、munger、stock-evaluation 判断。
