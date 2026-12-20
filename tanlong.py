# -*- coding: utf-8 -*-
"""探龙一号 · 短线起爆买点判定

核心定义（用户规则）：
  - 试盘线的收盘价 = 起爆成本价；以该价画一条水平线 = 起爆成本线。
  - 接下来任意一天，股价收盘价站稳/突破起爆成本线 = 短线起爆点（探龙一号K线）= 买点。
  - 细节：起爆买点当天的量接近试盘当天的量（可以大可以小，但不能小太多）
          → 起爆量 >= BREAKOUT_VOL_MIN_RATIO × 试盘量。

判定对象：传入个股日K（rows，按日期升序）的最后一根K = 当前交易日。
"""
from config import BREAKOUT_VOL_MIN_RATIO


def check_tanlong(rows, cost_price, probe_volume, probe_date=None):
    """判最后一根K是否为探龙一号买点。

    返回 dict:
      status  : 'tanlong'        → 标准探龙一号买点（突破+量能达标）
              | 'break_vol_short' → 已突破成本线但起爆量不足，非标准买点
              | 'watching'        → 未突破，继续观察
      trigger_date / trigger_close : 当前交易日日期与收盘
      cost_price / probe_volume    : 回显成本线、试盘量
      above_pct   : 当前收盘相对成本线的涨跌幅(%)
      vol_ratio   : 当前量 / 试盘量
      vol_ok      : 量能是否达标
      note        : 给学员看的中文说明
    """
    if not rows or cost_price is None:
        return {"status": "watching", "note": "暂无数据，无法判定"}
    last = rows[-1]
    close = last["close"]

    # 铁律：试盘日当日（或更早的K）不构成买点 —— 试盘日收盘价即起爆成本价，
    # 必须等后续交易日收盘突破成本线且量能达标才确认。（防止午盘快照价被当日收盘"突破"的假信号）
    if probe_date and last["date"] <= probe_date:
        return {
            "status": "watching",
            "trigger_date": last["date"],
            "trigger_close": close,
            "cost_price": cost_price,
            "probe_volume": probe_volume,
            "above_pct": round((close / cost_price - 1) * 100, 2) if cost_price else 0.0,
            "vol_ratio": (round(last["volume"] / probe_volume, 2) if probe_volume else None),
            "vol_ok": None,
            "note": (f"试盘日（{probe_date}）当日不构成买点：试盘日收盘价即起爆成本价（{cost_price}），"
                     f"需等后续交易日收盘站稳该线且量能达标，才确认探龙一号。"),
        }

    above = close > cost_price
    above_pct = (close / cost_price - 1) * 100 if cost_price else 0.0
    vol_ratio = (last["volume"] / probe_volume) if probe_volume else None
    vol_ok = (vol_ratio is not None) and (vol_ratio >= BREAKOUT_VOL_MIN_RATIO)

    out = {
        "status": "watching",
        "trigger_date": last["date"],
        "trigger_close": close,
        "cost_price": cost_price,
        "probe_volume": probe_volume,
        "above_pct": round(above_pct, 2),
        "vol_ratio": (round(vol_ratio, 2) if vol_ratio is not None else None),
        "vol_ok": vol_ok,
    }
    if above and vol_ok:
        out["status"] = "tanlong"
        out["note"] = (f"探龙一号买点：{last['date']} 收盘 {close} 突破起爆成本线 "
                       f"({cost_price})，且量能达标（起爆量/试盘量={vol_ratio:.2f} "
                       f"≥ {BREAKOUT_VOL_MIN_RATIO}），可列入买点观察。")
    elif above and not vol_ok:
        out["status"] = "break_vol_short"
        out["note"] = (f"已突破成本线但量能不足（起爆量/试盘量={vol_ratio:.2f} "
                       f"< {BREAKOUT_VOL_MIN_RATIO}），暂不构成标准探龙一号，继续观察量能。")
    else:
        out["note"] = (f"未突破起爆成本线（收 {close} / 成本线 {cost_price}，"
                       f"距成本线 {above_pct:.2f}%），继续观察。")
    return out
