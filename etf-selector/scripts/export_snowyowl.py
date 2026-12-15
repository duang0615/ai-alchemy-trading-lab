"""用你自己的雪鴞（SnowyOwl）帳號匯出 ETF 殖利率與基金規模。

這兩欄證交所免費 API 沒有，需要雪鴞資料包。沒有雪鴞帳號就跳過這支，
選股器的殖利率與規模欄先留空，其他功能照常能用。

用法：
    pip install SnowyOwlStrategy
    python export_snowyowl.py

帳號密碼用環境變數給，不要寫進程式碼、不要貼到公開的地方：
    SNOWYOWL_ID=你的信箱 SNOWYOWL_PWD=你的密碼 python export_snowyowl.py

匯出的 JSON 是付費資料，只供自己使用，不要公開上傳或散布。
"""
import datetime
import json
import os

import snowyowl as so

api = so.login(os.environ["SNOWYOWL_ID"], os.environ["SNOWYOWL_PWD"])
etfs = api.MSMP.list.get("etf", [])
today = datetime.date.today()

# 殖利率與除息日：MSMP「季股利資訊」
g = api.MSMP.季股利資訊
dividend = {}
for code in etfs:
    rec = {}
    if code in g.年殖利率.columns:
        s = g.年殖利率[code].dropna()
        if len(s):
            rec["yield_year"] = str(s.index[-1])
            rec["yield_pct"] = round(float(s.iloc[-1]), 2)
    if code in g.除息日_季.columns:
        pairs = []
        for idx, v in g.除息日_季[code].dropna().items():
            amt = None
            try:
                vv = g.現金股利_季.loc[idx, code]
                if vv == vv:
                    amt = round(float(vv), 4)
            except Exception:
                pass
            pairs.append((v.date(), amt))
        pairs.sort()
        past = [p for p in pairs if p[0] <= today]
        fut = [p for p in pairs if p[0] > today]
        if past:
            rec["last_exdiv_date"] = str(past[-1][0])
            rec["last_cash_dividend"] = past[-1][1]
        if fut:
            rec["next_exdiv_date"] = str(fut[0][0])
            rec["next_cash_dividend"] = fut[0][1]
    if rec:
        dividend[code] = rec

with open("snowyowl_dividend.json", "w", encoding="utf-8") as f:
    json.dump(
        {
            "source": "SnowyOwl MSMP 季股利資訊 (年殖利率/除息日_季/現金股利_季)",
            "as_of": str(today),
            "data": dividend,
        },
        f,
        ensure_ascii=False,
        indent=1,
    )
print("snowyowl_dividend.json", len(dividend), "檔")

# 基金規模：MSMP 日_K 市值_百萬，換算成億元
df = api.MSMP.日_K.市值_百萬
size = {}
last = df.iloc[-1]
for code in etfs:
    if code in df.columns:
        v = last[code]
        if v == v:
            size[code] = round(float(v) / 100, 1)

with open("snowyowl_size.json", "w", encoding="utf-8") as f:
    json.dump(
        {
            "source": "SnowyOwl MSMP 日_K 市值_百萬",
            "date": str(df.index[-1].date()),
            "unit": "億元",
            "data": size,
        },
        f,
        ensure_ascii=False,
        indent=1,
    )
print("snowyowl_size.json", len(size), "檔，資料日期", df.index[-1].date())
