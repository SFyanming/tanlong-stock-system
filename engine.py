# -*- coding: utf-8 -*-
"""试盘线筛选引擎
仅 Logic 2：当日试盘(prorobe_date == 今日)，问财单句(含收窄)预筛 + 自研逐日复核确认。
放量定义：量比>3 或 量/前5日均量>2；叠加 收阳 + 站上21日线 + 非涨停。"""
import time

from config import (MA_PERIOD, PROBE_WINDOW, VOL_RATIO_PREV,
                    VOL_AVG5_MULT, NON_LIMIT_PCT)
from kline_fetcher import fetch_with_window


def compute_ma21(rows):
    n = len(rows)
    ma = [None] * n
    for i in range(n):
        if i >= MA_PERIOD - 1:
            ma[i] = sum(r["close"] for r in rows[i - MA_PERIOD + 1:i + 1]) / MA_PERIOD
    return ma


def check_probe(rows, ma, i):
    """第 i 根K是否满足试盘线：放量(双倍条件任一)+收阳+站上21线+非涨停。"""
    if i <= 0:
        return None
    r, prev = rows[i], rows[i - 1]
    avg5 = sum(rows[j]["volume"] for j in range(max(0, i - 5), i)) / 5.0
    vol_cond = (
        (prev["volume"] > 0 and r["volume"] / prev["volume"] > VOL_RATIO_PREV)
        or (avg5 > 0 and r["volume"] / avg5 > VOL_AVG5_MULT)
    )
    yang = r["close"] > r["open"]
    above21 = (ma[i] is not None) and (r["close"] > ma[i])
    not_limit = r["change_pct"] < NON_LIMIT_PCT
    if vol_cond and yang and above21 and not_limit:
        vr = r["volume"] / prev["volume"] if prev["volume"] > 0 else 0.0
        va = r["volume"] / avg5 if avg5 > 0 else 0.0
        return {"vol_ratio": round(vr, 2), "vol_avg5": round(va, 2),
                "probe_volume": r["volume"]}
    return None


def make_record(code, meta, r, ma_i, metrics):
    return {
        "code": code, "name": meta.get("name", "?"), "concept": meta.get("concept", "-"),
        "probe_date": r["date"], "vol_ratio": metrics["vol_ratio"],
        "vol_avg5": metrics["vol_avg5"], "chg": round(r["change_pct"], 2),
        "close": r["close"], "ma21": round(ma_i, 2) if ma_i else None,
        # 探龙一号：试盘日收盘价即起爆成本价，试盘日成交量用于起爆量比对
        "cost_price": round(r["close"], 2),
        "probe_volume": metrics.get("probe_volume"),
    }


def run(l2_direct, end_date=None):
    """入参为问财当日试盘候选(list[{code,name,concept}])。返回 (l2_out, failed)。
    end_date 用于盘后缓存：指定末根K的交易日，使 check_probe 判的是那天而非真实今日。"""
    fetch_set = {x["code"]: x for x in l2_direct}

    klines, failed = {}, []
    for code, meta in fetch_set.items():
        try:
            klines[code] = fetch_with_window(code, end_date)
        except Exception:  # noqa: BLE001
            failed.append(code)
        time.sleep(0.3)
    if failed:                                # 失败补跑一轮
        retry = []
        for code in failed:
            try:
                klines[code] = fetch_with_window(code, end_date)
            except Exception:  # noqa: BLE001
                retry.append(code)
            time.sleep(0.3)
        failed = retry

    l2_out = []
    for code, meta in fetch_set.items():
        rows = klines.get(code)
        if not rows or len(rows) < MA_PERIOD:
            continue
        n = len(rows)
        ma = compute_ma21(rows)
        today_hit = check_probe(rows, ma, n - 1)   # 仅判当日
        if today_hit:
            l2_out.append(make_record(code, meta, rows[n - 1], ma[n - 1], today_hit))

    l2_out.sort(key=lambda x: x["vol_ratio"], reverse=True)
    return l2_out, failed
