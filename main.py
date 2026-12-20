# -*- coding: utf-8 -*-
"""试盘筛选系统 · 编排入口（仅当日试盘 Logic 2）
用法：python3 main.py
非交易日(周末)自动跳过；结果写入 output/ 目录（HTML + Markdown + JSON）。"""
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import (OUTPUT_DIR, REPORT_TITLE, narrow_items)
from iwencai_client import query_codes
from engine import run
from report import build_html, build_markdown

# L2 用基础句（实测稳定）；收窄条件不得拼进本句——组合句实测解析崩坏，
# 改为单条件逐查 + 本地交集（见 narrow_l2_locally）。
L2_CORE = ("今日成交量大于上一个交易日成交量3倍或今日成交量大于前5日均量的2倍，"
           "收盘价大于开盘价，涨跌幅小于9.8%，收盘价大于21日均线，非ST，非新股")
L2_QUERY = L2_CORE + "，所属概念"


def narrow_l2_locally(l2_raw):
    """L2 收窄：单条件逐句查问财（实测解析正常），本地取交集。单句失败则跳过该条（fail-open）。"""
    if not l2_raw:
        return l2_raw
    conds = narrow_items()
    if not conds:
        return l2_raw
    keep = None
    for cond in conds:
        try:
            pool, _ = query_codes(L2_CORE + cond + "，所属概念", max_limit=200)
        except Exception as e:  # noqa: BLE001
            print(f"  ⚠ L2 收窄单句失败，跳过该条({cond}): {e}")
            continue
        s = {x["code"] for x in pool}
        keep = s if keep is None else (keep & s)
    if keep is None:            # 全部失败 → 不收窄，保底不漏
        return l2_raw
    return [x for x in l2_raw if x["code"] in keep]


def is_trading_day():
    return datetime.date.today().weekday() < 5   # 跳过周六周日


def main():
    if not is_trading_day():
        print("非交易日(周末)，跳过。")
        return
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    print("→ 拉取 Logic 2 当日试盘（问财单句 + 收窄）...")
    l2_raw, cc2 = query_codes(L2_QUERY)
    l2_direct = narrow_l2_locally(l2_raw)
    print(f"  Logic 2 候选: {len(l2_direct)} 只（基础句 {len(l2_raw)} 只，收窄后保留）")

    print("→ 逐只拉日K并自研复核试盘线（全自动，无需人工）...")
    l2_out, failed = run(l2_direct)
    print(f"  Logic 2（当日试盘）复核命中: {len(l2_out)} 只")
    print(f"  拉取失败: {len(failed)} 只")

    date_str = datetime.date.today().isoformat()
    html = build_html(date_str, l2_out, failed, len(l2_direct))
    md = build_markdown(date_str, l2_out, failed, len(l2_direct))
    html_path = os.path.join(OUTPUT_DIR, f"shipan_{date_str}.html")
    md_path = os.path.join(OUTPUT_DIR, f"shipan_{date_str}.md")
    json_path = os.path.join(OUTPUT_DIR, f"shipan_{date_str}.json")
    open(html_path, "w", encoding="utf-8").write(html)
    open(md_path, "w", encoding="utf-8").write(md)
    json.dump({"date": date_str, "logic2": l2_out,
               "failed": failed, "pool_count": len(l2_direct)},
              open(json_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"→ 报告已生成:\n  {html_path}\n  {md_path}\n  {json_path}")


if __name__ == "__main__":
    main()
