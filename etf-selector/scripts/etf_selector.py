#!/usr/bin/env python3
"""ETF 選股器（免費版）：用證交所 OpenAPI 盤後資料篩選上市 ETF。

資料來源：https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL
免金鑰、盤後快照，沒有即時價。
預估淨值：https://mis.twse.com.tw/stock/data/all_etf.txt
（證交所基本市況報導網站 ETF 淨值揭露，投信預估值，非正式結算淨值；
差額 = 收盤價 − 預估淨值，正值溢價、負值折價）

用法範例：
  python3 etf_selector.py                      # 成交值前 15 名
  python3 etf_selector.py --sort change        # 漲幅排行
  python3 etf_selector.py --min-volume 10000   # 成交量至少 1 萬張
  python3 etf_selector.py --keyword 高股息      # 名稱含關鍵字
  python3 etf_selector.py --exclude-leveraged  # 排除槓桿/反向
"""
import argparse
import json
import urllib.request

URL = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
NAV_URL = "https://mis.twse.com.tw/stock/data/all_etf.txt"


def fetch():
    req = urllib.request.Request(
        URL, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def fetch_nav():
    """回傳 {代號: 預估淨值}；抓不到就回空 dict，列表照常顯示。"""
    req = urllib.request.Request(
        NAV_URL,
        headers={
            "User-Agent": "Mozilla/5.0",
            "Referer": "https://mis.twse.com.tw/stock/etf_nav.jsp?ex=tse",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
    except Exception:
        return {}
    nav = {}
    for group in data.get("a1", []):
        for row in group.get("msgArray", []):
            value = num(row.get("f"))
            if row.get("a") and value is not None:
                nav[row["a"]] = value
    return nav


def num(s):
    try:
        return float(str(s).replace(",", ""))
    except (TypeError, ValueError):
        return None


def main():
    p = argparse.ArgumentParser(description="ETF 選股器（證交所免費 OpenAPI）")
    p.add_argument("--sort", choices=["value", "volume", "change"], default="value",
                   help="排序：value 成交值 / volume 成交量 / change 漲跌幅")
    p.add_argument("--min-volume", type=float, default=0, help="成交量下限（張）")
    p.add_argument("--min-change", type=float, default=None, help="漲跌幅下限（%）")
    p.add_argument("--max-change", type=float, default=None, help="漲跌幅上限（%）")
    p.add_argument("--keyword", default="", help="名稱關鍵字，例如 高股息、債、主動")
    p.add_argument("--exclude-leveraged", action="store_true", help="排除槓桿與反向 ETF")
    p.add_argument("--top", type=int, default=15, help="顯示前幾名")
    args = p.parse_args()

    nav_map = fetch_nav()
    rows = []
    date = ""
    for d in fetch():
        code = d.get("Code", "")
        if not code.startswith("00"):  # ETF 代號以 00 開頭
            continue
        close, change = num(d.get("ClosingPrice")), num(d.get("Change"))
        volume, value = num(d.get("TradeVolume")), num(d.get("TradeValue"))
        if close is None or change is None or volume is None or value is None:
            continue
        prev = close - change
        pct = change / prev * 100 if prev else 0.0
        date = d.get("Date", date)
        nav = nav_map.get(code)
        rows.append({
            "code": code, "name": d.get("Name", ""), "close": close,
            "nav": nav, "diff": (close - nav) if nav is not None else None,
            "pct": pct, "lots": volume / 1000, "value_yi": value / 1e8,
        })

    total = len(rows)
    if args.keyword:
        rows = [r for r in rows if args.keyword in r["name"]]
    if args.exclude_leveraged:
        rows = [r for r in rows if not any(k in r["name"] for k in ("正2", "反1", "槓桿", "反向"))]
    rows = [r for r in rows if r["lots"] >= args.min_volume]
    if args.min_change is not None:
        rows = [r for r in rows if r["pct"] >= args.min_change]
    if args.max_change is not None:
        rows = [r for r in rows if r["pct"] <= args.max_change]

    key = {"value": "value_yi", "volume": "lots", "change": "pct"}[args.sort]
    rows.sort(key=lambda r: r[key], reverse=True)

    print(f"資料日期 {date}（民國年）｜上市 ETF 共 {total} 檔，符合條件 {len(rows)} 檔")
    print(f"{'代號':<8}{'名稱':<22}{'收盤':>8}{'預估淨值':>10}{'差額':>8}{'漲跌%':>8}{'成交張數':>12}{'成交值(億)':>12}")
    for r in rows[:args.top]:
        nav_s = f"{r['nav']:.2f}" if r["nav"] is not None else "—"
        diff_s = f"{r['diff']:+.2f}" if r["diff"] is not None else "—"
        print(f"{r['code']:<8}{r['name']:<22}{r['close']:>8.2f}{nav_s:>10}{diff_s:>8}"
              f"{r['pct']:>8.2f}{r['lots']:>12,.0f}{r['value_yi']:>12.1f}")


if __name__ == "__main__":
    main()
