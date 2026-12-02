import time
import requests
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone

# ==========================================
# 1. 全部 29 个行业指数配置表
#    格式: (指数名称, 候选指数代码列表, 兜底ETF代码, 底部档%, 清仓分位%, 基金代码, 对应基金)
# ==========================================
PORTFOLIO_CONFIG = [
    # --- 原有 19 个行业指数 ---
    ("国证粮食产业指数", ["399365"], "sz159698", 5.0, 80, "159698", "鹏华国证粮食产业ETF"),
    ("有色金属", ["1.000819"], "sh512400", 1.0, 95, "512400", "南方中证申万有色金属ETF"),
    ("国证新能源汽车指数", ["399417"], "sz160225", 1.0, 90, "160225", "国泰国证新能源汽车指数（LOF）A"),
    ("中证军工指数", ["399967"], "sh512660", 1.0, 80, "512660", "国泰中证军工ETF"),
    ("中证环保产业指数", ["000827"], "sh512580", 1.0, 95, "512580", "广发中证环保产业ETF"),
    ("国证钢铁行业指数", ["399440"], "sz168203", 1.0, 90, "168203", "国联国证钢铁行业指数（LOF）A"),
    ("中证软件服务指数", ["930601"], "sz159852", 1.0, 80, "159852", "嘉实中证软件服务ETF"),
    ("国证通信指数", ["399389"], "sz159507", 1.0, 80, "159507", "广发国证通信ETF"),
    ("中证高铁产业指数", ["399807"], "sz160135", 1.0, 80, "160135", "南方中证高铁产业指数（LOF）A"),
    ("中证传媒指数", ["399971"], "sh512980", 1.0, 80, "512980", "广发中证传媒ETF"),
    ("国证证券龙头指数", ["399437"], "sz159993", 1.0, 80, "159993", "鹏华国证证券龙头ETF"),
    ("国证石油天然气指数", ["399439"], "sz159697", 1.0, 80, "159697", "鹏华国证石油天然气ETF"),
    ("国证绿色电力指数", ["399438"], "sz159625", 1.0, 80, "159625", "嘉实国证绿色电力ETF"),
    ("中证煤炭指数", ["399998"], "sh515220", 1.0, 95, "515220", "国泰中证煤炭ETF"),
    ("细分医药", ["000814"], "sh512120", 1.0, 90, "512120", "华安中证细分医药ETF"),
    ("国证食品饮料行业指数", ["399396"], "sz159843", 1.0, 80, "159843", "招商国证食品饮料ETF"),
    ("国证物流行业指数", ["399353"], "sh561320", 1.0, 80, "561320", "国泰中证内地运输主题ETF"),
    ("中证方正富邦保险主题指数", ["399809"], "sz167301", 1.0, 80, "167301", "方正富邦中证保险主题指数A"),
    ("国证银行行业指数", ["399431"], "sh512800", 5.0, 80, "512800", "华宝中证银行ETF"),

    # --- 新增 10 个二级行业指数 ---
    ("中证光伏产业指数", ["931151"], "sh515790", 1.0, 80, "515790", "华泰柏瑞中证光伏产业ETF"),
    ("中证细分化工产业指数", ["000813"], "sh516020", 1.0, 90, "516020", "华泰柏瑞中证细分化工产业ETF"),
    ("中证工程机械主题指数", ["931752"], "sh560280", 1.0, 80, "560280", "广发中证工程机械主题ETF"),
    ("恒生A股电网设备指数", ["HSCAUPG"], "sz159320", 1.0, 80, "159320", "广发恒生A股电网设备ETF"),
    ("中证细分旅游主题指数", ["930633"], "sz159766", 1.0, 80, "159766", "富国中证旅游主题ETF"),
    ("中证消费电子主题指数", ["931494"], "sz159732", 1.0, 80, "159732", "华夏中证消费电子主题ETF"),
    ("中证机器人指数", ["H30590"], "sh562500", 1.0, 90, "562500", "华夏中证机器人ETF"),
    ("中证全指家用电器指数", ["930697"], "sz159996", 5.0, 90, "159996", "国泰中证全指家用电器ETF"),
    ("中证全指半导体指数", ["H30184"], "sh512480", 1.0, 95, "512480", "国联安中证全指半导体ETF"),
    ("中证畜牧养殖指数", ["930707"], "sz159865", 5.0, 80, "159865", "国泰中证畜牧养殖ETF"),
]

# ==========================================
# 2. 强制使用北京时间 (UTC+8) 计算动态 10 年窗口
# ==========================================
BJ_TZ = timezone(timedelta(hours=8))
now = datetime.now(BJ_TZ)
END_DATE_STR = now.strftime("%Y%m%d")
WINDOW_START_DATE = (now - timedelta(days=3652)).strftime("%Y-%m-%d")
FETCH_BEG_DATE = (now - timedelta(days=4400)).strftime("%Y%m%d")
WATCH_THRESHOLD = 15.0

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
})

def expand_secids(raw_codes):
    secids = []
    for c in raw_codes:
        if "." in c:
            secids.append(c)
        elif c.startswith("HS"):
            secids.extend([f"100.{c}", f"124.{c}"])
        elif c.startswith(("93", "H3")):
            secids.extend([f"2.{c}", f"1.{c}", f"0.{c}"])
        elif c.startswith("000"):
            secids.extend([f"1.{c}", f"2.{c}", f"0.{c}"])
        elif c.startswith(("399", "98")):
            secids.extend([f"0.{c}", f"2.{c}", f"1.{c}"])
        else:
            secids.extend([f"1.{c}", f"0.{c}", f"2.{c}"])
    return list(dict.fromkeys(secids))

def fetch_eastmoney_kline(secid):
    url = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
    params = {
        "secid": secid,
        "fields1": "f1,f2,f3,f4,f5,f6",
        "fields2": "f51,f52,f53,f54,f55,f56",
        "klt": "101",
        "fqt": "1",
        "beg": FETCH_BEG_DATE,
        "end": END_DATE_STR,
        "lmt": "6000",
    }
    try:
        resp = session.get(url, params=params, headers={"Referer": "https://quote.eastmoney.com/"}, timeout=12).json()
        klines = (resp.get("data") or {}).get("klines") or []
        if not klines:
            return pd.DataFrame()
        df = pd.DataFrame([x.split(",")[:6] for x in klines], columns=["日期", "开盘", "收盘", "最高", "最低", "成交量"])
        df["收盘"] = pd.to_numeric(df["收盘"], errors="coerce")
        df.drop_duplicates(subset=["日期"], inplace=True)
        df.sort_values("日期", inplace=True)
        df.reset_index(drop=True, inplace=True)
        return df
    except Exception:
        return pd.DataFrame()

def fetch_tencent_fallback(symbol):
    cur_year = now.year
    chunks = [
        (f"{cur_year - 12}-01-01", f"{cur_year - 8}-12-31"),
        (f"{cur_year - 7}-01-01", f"{cur_year - 4}-12-31"),
        (f"{cur_year - 3}-01-01", f"{cur_year}-12-31"),
    ]
    records = []
    for beg, end in chunks:
        url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={symbol},day,{beg},{end},1500,qfq"
        try:
            resp = session.get(url, headers={"Referer": "https://gu.qq.com/"}, timeout=12).json()
            data = (resp.get("data") or {}).get(symbol) or {}
            klines = data.get("qfqday") or data.get("day") or []
            for row in klines:
                records.append(row[:6])
        except Exception:
            pass
        time.sleep(0.25)
    if not records:
        return pd.DataFrame()
    df = pd.DataFrame(records, columns=["日期", "开盘", "收盘", "最高", "最低", "成交量"])
    df["收盘"] = pd.to_numeric(df["收盘"], errors="coerce")
    df.drop_duplicates(subset=["日期"], inplace=True)
    df.sort_values("日期", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df

def get_longest_series(raw_codes, fb_etf):
    best_df = pd.DataFrame()
    for sid in expand_secids(raw_codes):
        df = fetch_eastmoney_kline(sid)
        if len(df) > len(best_df):
            best_df = df
        if len(best_df) >= 2680:
            break
        time.sleep(0.15)
    if len(best_df) < 2680:
        etf_df = fetch_tencent_fallback(fb_etf)
        if len(etf_df) > len(best_df):
            best_df = etf_df
    return best_df

def exit_cell(percentile, target, is_current):
    if not is_current or pd.isna(percentile):
        return f'<td class="col-exit">{target}% · 待更新</td>'
    if percentile >= target:
        return f'<td class="col-exit exit-hit">{target}% · 已触发</td>'
    return f'<td class="col-exit">{target}%</td>'


def main():
    print(f"[{now.strftime('%Y-%m-%d %H:%M:%S')}] 开始抓取 29 个行业指数...")
    records = []

    for idx_name, raw_codes, fb_etf, bottom_tier, exit_tier, fund_code, fund_name in PORTFOLIO_CONFIG:
        df = get_longest_series(raw_codes, fb_etf)
        time.sleep(0.2)

        df_win = pd.DataFrame()
        if len(df) >= 250:
            df["MA250"] = df["收盘"].rolling(window=250, min_periods=250).mean()
            df["偏离率"] = (df["收盘"] - df["MA250"]) / df["MA250"]
            df_win = df[df["日期"] >= WINDOW_START_DATE].dropna(subset=["偏离率"]).copy()

        if df_win.empty:
            records.append({
                "状态": "未确认", "指数名称": idx_name, "行情日期": "-",
                "年线偏离率": np.nan, "历史百分位": np.nan, "底部档": bottom_tier, "清仓分位": exit_tier,
                "有效跨度": "不足1年", "基金代码": fund_code, "对应基金": fund_name,
                "_priority": 3, "_css": "row-unknown"
            })
            continue

        latest_date = df_win["日期"].iloc[-1]
        latest_dev = df_win["偏离率"].iloc[-1]
        pct_rank = (df_win["偏离率"] <= latest_dev).mean() * 100
        dev_pct = latest_dev * 100
        span_yr = min(10.0, round(len(df_win) / 243, 1))
        span_str = f"{span_yr:.1f}年"

        if pct_rank <= bottom_tier:
            st, prio, css = "红 · 底部区", 0, "row-red"
        elif pct_rank <= WATCH_THRESHOLD:
            st, prio, css = "黄 · 观察区", 1, "row-yellow"
        else:
            st, prio, css = "常规", 2, "row-normal"

        records.append({
            "状态": st, "指数名称": idx_name, "行情日期": latest_date,
            "年线偏离率": dev_pct, "历史百分位": pct_rank, "底部档": bottom_tier, "清仓分位": exit_tier,
            "有效跨度": span_str, "基金代码": fund_code, "对应基金": fund_name,
            "_priority": prio, "_css": css
        })

    result_df = pd.DataFrame(records)
    if result_df["历史百分位"].isna().all():
        raise RuntimeError("全部行情缺失，保留上次看板。")
    result_df.sort_values(by=["_priority", "历史百分位"], ascending=[True, True], inplace=True)
    result_df.reset_index(drop=True, inplace=True)

    red_cnt = (result_df["状态"] == "红 · 底部区").sum()
    yellow_cnt = (result_df["状态"] == "黄 · 观察区").sum()
    normal_cnt = (result_df["状态"] == "常规").sum()
    unknown_cnt = (result_df["状态"] == "未确认").sum()
    valid_dates = result_df[result_df["行情日期"] != "-"]["行情日期"]
    latest_market_date = valid_dates.max() if len(valid_dates) > 0 else now.strftime("%Y-%m-%d")
    run_time_str = now.strftime("%Y-%m-%d %H:%M")

    rows_html = []
    for _, r in result_df.iterrows():
        dev_str = f"{r['年线偏离率']:.2f}%" if pd.notna(r["年线偏离率"]) else "-"
        pct_str = f"{r['历史百分位']:.3f}%" if pd.notna(r["历史百分位"]) else "-"
        bot_str = f"{int(r['底部档'])}%"
        span_cls = "span-full" if r["有效跨度"] == "10.0年" else "span-short"
        rows_html.append(f"""
        <tr class="{r['_css']}">
          <td class="col-status status-text">{r['状态']}</td>
          <td class="col-name">{r['指数名称']}</td>
          <td class="col-date">{r['行情日期']}</td>
          <td class="col-num">{dev_str}</td>
          <td class="col-num">{pct_str}</td>
          <td class="col-num">{bot_str}</td>
          {exit_cell(r["历史百分位"], r["清仓分位"], r["行情日期"] == latest_market_date)}
          <td class="col-span"><span class="{span_cls}">{r['有效跨度']}</span></td>
          <td class="col-code">{r['基金代码']}</td>
          <td class="col-fund">{r['对应基金']}</td>
        </tr>
        """)

    html_page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>全市场29行业年线偏离率监控看板 ({latest_market_date})</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", "Segoe UI", sans-serif;
    background-color: #ffffff;
    color: #1f2937;
    margin: 12px;
  }}
  .dashboard-wrap {{
    max-width: 1120px;
    margin: 0 auto;
    background: #ffffff;
  }}
  .summary-header {{
    padding: 4px 4px 12px 4px;
    line-height: 1.8;
  }}
  .summary-meta {{
    color: #6b7280;
    font-size: 13.5px;
  }}
  .summary-counts {{
    font-size: 15px;
    font-weight: 500;
  }}
  .cnt-red {{ color: #c93b3b; font-weight: 700; }}
  .cnt-yellow {{ color: #b7891e; font-weight: 700; }}
  .cnt-normal {{ color: #4b5563; }}
  .sep {{ color: #9ca3af; margin: 0 8px; }}

  .table-container {{
    width: 100%;
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
  }}
  table.monitor-table {{
    width: 100%;
    min-width: 970px;
    border-collapse: collapse;
    font-size: 14.5px;
    table-layout: fixed;
  }}
  table.monitor-table thead th {{
    background-color: #ffffff;
    color: #111827;
    font-weight: 700;
    text-align: center;
    padding: 10px 6px;
    border-bottom: 1.5px solid #d1d5db;
    line-height: 1.35;
  }}
  table.monitor-table tbody td {{
    padding: 8px 6px;
    border-bottom: 1px solid #e5e7eb;
    vertical-align: middle;
    line-height: 1.4;
  }}
  table.monitor-table tbody tr:hover {{
    filter: brightness(0.97);
  }}

  /* 手机端横向滑动时固定首列“状态” */
  .col-status {{
    width: 10%;
    text-align: left;
    padding-left: 8px !important;
    position: sticky;
    left: 0;
    z-index: 2;
  }}
  thead th:first-child {{
    position: sticky;
    left: 0;
    z-index: 3;
    background-color: #ffffff;
  }}
  .col-name   {{ width: 18%; text-align: left; }}
  .col-date   {{ width: 10.5%; text-align: left; }}
  .col-num    {{ width: 8.5%; text-align: center; font-variant-numeric: tabular-nums; }}
  .col-span   {{ width: 7.2%; text-align: center; font-size: 13px; }}
  .col-code   {{ width: 8.3%; text-align: center; font-variant-numeric: tabular-nums; }}
  .col-fund   {{ width: 20.5%; text-align: left; }}

  .col-exit {{ width: 9%; text-align: center; font-variant-numeric: tabular-nums; }}
  td.exit-hit {{ background-color: #642c86; color: #fff; font-weight: 700; }}

  .span-full  {{ color: #374151; }}
  .span-short {{ color: #9ca3af; }}

  tr.row-red, tr.row-red td.col-status {{ background-color: #ffd7d8; }}
  tr.row-red .status-text {{ color: #c93b3b; font-weight: 700; }}

  tr.row-yellow, tr.row-yellow td.col-status {{ background-color: #fff1b4; }}
  tr.row-yellow .status-text {{ color: #6e5d1a; font-weight: 600; }}

  tr.row-normal, tr.row-normal td.col-status {{ background-color: #ffffff; }}
  tr.row-normal .status-text {{ color: #4a5568; }}

  tr.row-unknown, tr.row-unknown td.col-status {{ background-color: #f3f4f6; }}
</style>
</head>
<body>
<div class="dashboard-wrap">
  <div class="summary-header">
    <div class="summary-meta">刷新时间：{run_time_str} (北京时间) <span class="sep">|</span> 最新收盘日：{latest_market_date} <span class="sep">|</span> 共 {len(result_df)} 行</div>
    <div class="summary-counts">
      <span class="cnt-red">红色 {red_cnt}</span>
      <span class="sep">|</span>
      <span class="cnt-yellow">黄色 {yellow_cnt}</span>
      <span class="sep">|</span>
      <span class="cnt-normal">常规 {normal_cnt}</span>
      <span class="sep">|</span>
      <span class="cnt-normal">未确认 {unknown_cnt}</span>
    </div>
  </div>

  <div class="table-container">
    <table class="monitor-table">
      <thead>
        <tr>
          <th>状态</th>
          <th>指数名称</th>
          <th>行情日期</th>
          <th>年线偏离<br>率</th>
          <th>历史百分<br>位</th>
          <th>底部<br>档</th>
          <th class="col-exit" title="当日历史百分位达到或超过该阈值时标紫">清仓分位</th>
          <th>数据<br>跨度</th>
          <th>基金代<br>码</th>
          <th>对应基金</th>
        </tr>
      </thead>
      <tbody>
        {''.join(rows_html)}
      </tbody>
    </table>
  </div>
</div>
</body>
</html>
"""

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html_page)
    print(f"成功生成 index.html（最新收盘日：{latest_market_date}）")

if __name__ == "__main__":
    main()
