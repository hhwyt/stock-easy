"""取三口径估值的原始数据：价格来自本机 IB Gateway，财务来自 SEC XBRL companyfacts。

用法：python3 fetch_inputs.py TICKER OUT.json [--price 收盘价] [--ib-port 4001]
价格二选一：
  默认从本机 IB Gateway / TWS 取（需要 uv，Gateway 已登录并监听 127.0.0.1:<ib-port>，只读连接）；
  没有 IB 就用 --price 传入你自己核对过的收盘价。
SEC 要求请求带联系方式：设环境变量 SEC_USER_AGENT="名字 邮箱"，不设就用一个通用标识。
输出的 JSON 是 three_lens.py 的输入草稿：数据字段已填，判断字段（haircut、normal 等）留给分析者填。
"""
import json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request
from datetime import date

UA = {"User-Agent": os.environ.get("SEC_USER_AGENT") or "stock-easy research-client admin@example.com"}
if not os.environ.get("SEC_USER_AGENT"):
    print('提示：SEC 要求请求带联系方式，建议设置 SEC_USER_AGENT="名字 邮箱"；现在先用通用标识。', file=sys.stderr)
TICKER, OUT = sys.argv[1].upper(), sys.argv[2]
ARGS = sys.argv[3:]
MANUAL_PRICE = float(ARGS[ARGS.index("--price") + 1]) if "--price" in ARGS else None
IB_PORT = int(ARGS[ARGS.index("--ib-port") + 1]) if "--ib-port" in ARGS else 4001

FLOW = {
    "revenue": ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"],
    "net_income": ["NetIncomeLoss"],
    "operating_income": ["OperatingIncomeLoss"],
    "pretax_income": ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                      "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"],
    "income_tax": ["IncomeTaxExpenseBenefit"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
}
INSTANT = {
    "cash": ["CashAndCashEquivalentsAtCarryingValue"],
    "short_term_investments": ["AvailableForSaleSecuritiesDebtSecuritiesCurrent", "MarketableSecuritiesCurrent", "ShortTermInvestments"],
    "debt_noncurrent": ["LongTermDebtNoncurrent", "LongTermDebt"],
    "debt_current": ["LongTermDebtCurrent", "DebtCurrent"],
    "accounts_receivable": ["AccountsReceivableNetCurrent"],
    "inventory": ["InventoryNet"],
}


def get(url):
    time.sleep(0.2)
    for attempt in range(3):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60))
        except urllib.error.HTTPError as e:
            if e.code == 403: sys.exit('SEC 拒绝了请求（403）：设置环境变量 SEC_USER_AGENT="你的名字 你的邮箱" 后重试。')
            if attempt == 2: raise
            time.sleep(5)
        except Exception:
            if attempt == 2: raise
            time.sleep(5)


def d(s): return date.fromisoformat(s)
def dur(f): return (d(f["end"]) - d(f["start"])).days


def facts(cf, names, unit="USD"):
    """在候选标签里选数据最新的一个。"""
    best = []
    for n in names:
        node = cf["facts"].get("us-gaap", {}).get(n)
        if not node or unit not in node["units"]: continue
        fs = [f for f in node["units"][unit] if f.get("form") in ("10-K", "10-Q", "10-K/A")]
        if fs and (not best or max(f["end"] for f in fs) > max(f["end"] for f in best)): best = fs
    return best


def annual(fs):
    out = {}
    for f in fs:
        if "start" in f and 350 <= dur(f) <= 380 and f["form"].startswith("10-K"): out[f["end"]] = f["val"]
    return dict(sorted(out.items()))


def ttm(fs):
    """TTM = 上个财年 + 今年累计 − 去年同期累计。"""
    a = annual(fs)
    if not a: return None, None
    fy_end = max(a)
    ytd = [f for f in fs if "start" in f and f["form"] == "10-Q" and d(f["end"]) > d(fy_end)
           and abs((d(f["start"]) - d(fy_end)).days) <= 7]
    if not ytd: return a[fy_end], fy_end
    cur = max(ytd, key=lambda f: (f["end"], dur(f)))
    prev = [f for f in fs if "start" in f and abs(dur(f) - dur(cur)) <= 7
            and 350 <= (d(cur["end"]) - d(f["end"])).days <= 380]
    if not prev: return a[fy_end], fy_end
    return a[fy_end] + cur["val"] - prev[-1]["val"], cur["end"]


def latest_quarter(fs):
    q = [f for f in fs if "start" in f and 80 <= dur(f) <= 100]
    if not q: return None, None
    f = max(q, key=lambda f: f["end"])
    return f["val"], f["end"]


def latest_instant(fs):
    fs = [f for f in fs if "start" not in f]
    if not fs: return None, None
    f = max(fs, key=lambda f: f["end"])
    return f["val"], f["end"]


def ib_price(ticker):
    code = f"""
from ib_async import IB, Stock
from ib_async.ib import StartupFetch
ib = IB(); ib.connect('127.0.0.1', {IB_PORT}, clientId=41, timeout=20, readonly=True, fetchFields=StartupFetch(0))
c = Stock({ticker!r}.replace(' ', '.'), 'SMART', 'USD'); ib.qualifyContracts(c)
bars = ib.reqHistoricalData(c, '', '1 Y', '1 day', 'TRADES', True, timeout=60)
print(bars[-1].date, bars[-1].close, max(b.high for b in bars), min(b.low for b in bars))
ib.disconnect()
"""
    r = subprocess.run(["uv", "run", "-q", "--no-project", "--with", "ib_async", "python", "-I", "-c", code],
                       capture_output=True, text=True, timeout=120, cwd=tempfile.gettempdir())
    line = [l for l in r.stdout.splitlines() if l.strip()][-1:] if r.stdout else []
    if r.returncode or not line:
        sys.exit(f"IB 取价失败（{r.stderr.strip()[-300:]}）。检查 127.0.0.1:{IB_PORT} 是否在监听、Gateway 是否已登录，"
                 "稍后重试；没有 IB 就用 --price 传入自己核对过的收盘价。")
    dt, close, hi, lo = line[0].split()
    return {"date": dt, "close": float(close), "high_52w": float(hi), "low_52w": float(lo)}


tick = get("https://www.sec.gov/files/company_tickers.json")
cik = {v["ticker"].upper(): v["cik_str"] for v in tick.values()}
c = cik.get(TICKER.replace(".", "-").replace(" ", "-")) or cik.get(TICKER)
if not c: sys.exit(f"SEC 里找不到 {TICKER} 的 CIK（非美国公司或代码有误），财务数据要从公司年报手工取。")
cf = get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c:010d}.json")

res = {"ticker": TICKER, "name": cf.get("entityName"), "cik": c, "sec": {}}
for k, names in FLOW.items():
    fs = facts(cf, names)
    v, end = ttm(fs)
    qv, qend = latest_quarter(fs)
    res["sec"][k] = {"ttm": v, "ttm_end": end, "latest_quarter": qv, "latest_quarter_end": qend,
                     "annual": {e[:7]: x for e, x in list(annual(fs).items())[-10:]}}
for k, names in INSTANT.items():
    v, end = latest_instant(facts(cf, names))
    res["sec"][k] = {"value": v, "end": end}
dil = facts(cf, ["WeightedAverageNumberOfDilutedSharesOutstanding"], "shares")
v, end = latest_quarter(dil)
so = cf["facts"].get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares", [])
so_end = max((f["end"] for f in so), default=None)
res["sec"]["shares_diluted_latest_quarter"] = {"value": v, "end": end}
res["sec"]["shares_outstanding_cover"] = {"value": sum(f["val"] for f in so if f["end"] == so_end) if so else None, "end": so_end}

res["price"] = {"close": MANUAL_PRICE, "source": "manual"} if MANUAL_PRICE else ib_price(TICKER)

s = res["sec"]
g = lambda k: s[k]["ttm"] or 0
res["draft_inputs"] = {
    "price": res.get("price", {}).get("close"),
    "shares": s["shares_diluted_latest_quarter"]["value"] or s["shares_outstanding_cover"]["value"],
    "discount_rate": 0.05,
    "haircut": {"pct": 0, "reason": ""},
    "net_cash": sum((s[k]["value"] or 0) for k in ("cash", "short_term_investments")) - sum((s[k]["value"] or 0) for k in ("debt_noncurrent", "debt_current")),
    "cash_lens": {"cfo": g("cfo"), "capex": g("capex"), "sbc": g("sbc")},
    "profit_lens": {"net_income": g("net_income"), "one_off_adjustment": 0},
    "run_rate_lens": None,
    "normal_lens": {"revenue": g("revenue"), "net_margin_low": None, "net_margin_high": None, "cash_conversion": None},
}
# 参考值：过去 5 个财年的净利率区间和现金转化率（Σ(经营现金流 − 资本开支 − 股权激励) ÷ Σ净利润）
A = {k: s[k]["annual"] for k in ("revenue", "net_income", "cfo", "capex", "sbc")}
yrs = [e for e in A["net_income"] if all(e in A[k] for k in ("revenue", "cfo", "capex"))][-5:]
if yrs:
    margins = [A["net_income"][e] / A["revenue"][e] for e in yrs]
    ni_sum = sum(A["net_income"][e] for e in yrs)
    own_sum = sum(A["cfo"][e] - A["capex"][e] - A["sbc"].get(e, 0) for e in yrs)
    res["reference_5y"] = {"years": yrs, "net_margins": [round(m, 3) for m in margins],
                           "cash_conversion": round(own_sum / ni_sum, 3) if ni_sum > 0 else None}
json.dump(res, open(OUT, "w"), indent=1, ensure_ascii=False)
print(f"OK {TICKER} {res['name']}；SEC TTM 截至 {s['revenue']['ttm_end']}；价格 {res.get('price')}")
print("提醒：如果公司在这之后发布了新一季财报但 10-Q 还没进 XBRL，用 8-K 新闻稿手工补 TTM。")
