"""三口径毛估估：现金口径、利润口径、正常年口径（可选再加「最新季度年化」）。

用法：python3 three_lens.py INPUT.json
INPUT.json 的 "inputs" 字段（金额一律美元原值，比例用小数）：
  price, shares, discount_rate, net_cash
  haircut: {pct, reason}                 对所有口径同样砍掉的比例（如某地区收入归零）
  cash_lens: {cfo, capex, sbc}           TTM 所有者现金流 = 经营现金流 − 资本开支 − 股权激励
  profit_lens: {net_income, one_off_adjustment}   TTM 扣非净利润（GAAP 已含股权激励费用，不再扣）
  run_rate_lens: null 或 {net_income, note}       最新季度年化扣非净利润（和 TTM 差 30% 以上时填）
  normal_lens: {revenue, net_margin_low, net_margin_high, cash_conversion}
               正常年现金 = 正常年收入 × 正常净利率 × 现金转化率
输出：markdown 表。价值 = 年现金 ÷ 折现率 + 净现金；收益率、回本年数、隐含增长都按「市值 − 净现金」算。
"""
import json, sys

src = json.load(open(sys.argv[1]))
x = src.get("inputs") or src["draft_inputs"]
p, sh, r = x["price"], x["shares"], x["discount_rate"]
net_cash = x.get("net_cash") or 0
keep = 1 - (x.get("haircut") or {}).get("pct", 0)
mcap = p * sh
business = mcap - net_cash  # 买下生意本身付的钱

c, pr, n = x["cash_lens"], x["profit_lens"], x["normal_lens"]
rows = [("现金口径（TTM 经营现金流 − 资本开支 − 股权激励）", (c["cfo"] - c["capex"] - c["sbc"]) * keep),
        ("利润口径（TTM 扣非净利润）", (pr["net_income"] + pr.get("one_off_adjustment", 0)) * keep)]
if x.get("run_rate_lens"):
    rows.append((f"最新季度年化（{x['run_rate_lens'].get('note', '')}）", x["run_rate_lens"]["net_income"] * keep))
for tag, m in (("低", n["net_margin_low"]), ("高", n["net_margin_high"])):
    rows.append((f"正常年（收入 × 净利率 {m:.0%} × 转化率 {n['cash_conversion']:.0%}）{tag}",
                 n["revenue"] * keep * m * n["cash_conversion"]))

yi = lambda v: f"{v / 1e8:,.0f}"
print(f"**{src.get('name', '')}（{src.get('ticker', '')}）** 现价 {p:.2f}，市值 {yi(mcap)} 亿美元，"
      f"净现金 {yi(net_cash)} 亿，机会成本 {r:.0%}" + (f"，所有口径砍掉 {1 - keep:.0%}（{x['haircut'].get('reason', '')}）" if keep < 1 else "") + "\n")
print("| 口径 | 年现金（亿美元） | 年化收益率 | 比机会成本 | 回本年数 | 每股价值 | 现价 ÷ 价值 | 现价隐含永续增长 |")
print("|---|---|---|---|---|---|---|---|")
for name, cf in rows:
    if cf <= 0:
        print(f"| {name} | {yi(cf)} | 负 | - | - | - | - | - |"); continue
    y = cf / business
    value = (cf / r + net_cash) / sh
    print(f"| {name} | {yi(cf)} | {y:.1%} | {(y - r) * 100:+.1f} 个点 | {business / cf:.0f} 年 | {value:.0f} | "
          f"{p / value:.2f} | {(r - y) * 100:+.1f}% |")
