# -*- coding: utf-8 -*-
"""试盘筛选系统 · 参数中心（改这里即可调策略，无需动引擎）"""
import os


# ============ 问财 API ============
def get_iwencai_key():
    k = os.environ.get("IWENCAI_API_KEY")
    if k and k.strip():
        return k.strip()
    p = os.path.expanduser("~/.workbuddy/iwencai_key")
    if os.path.exists(p):
        v = open(p, encoding="utf-8").read().strip()
        if v:
            return v
    raise RuntimeError("未找到 IWENCAI_API_KEY：请在环境变量或 ~/.workbuddy/iwencai_key 中配置")


IWENCAI_URL = "https://openapi.iwencai.com/v1/query2data"


# ============ westock 行情终端 ============
WESTOCK_BIN = os.path.expanduser("~/.local/bin/westock")


# ============ 筛选核心参数 ============
MA_PERIOD = 21            # 站稳的均线周期
PROBE_WINDOW = 10         # 近 N 个交易日回看窗口
VOL_RATIO_PREV = 3.0      # 条件A：当日量 / 昨量 > 此值  → 三倍量试盘
VOL_AVG5_MULT = 2.0       # 条件B：当日量 / 前5日均量 > 此值 → 倍量过前五
NON_LIMIT_PCT = 9.8       # 非涨停阈值（<9.8% 兼容主板/创业板/科创板）
PROBE_DAYS_BACK = 75      # 拉取历史交易日天数（需 >= MA_PERIOD + PROBE_WINDOW）

# ============ 探龙一号（短线起爆买点） ============
# 试盘日收盘价 = 起爆成本价；以该价画水平线为「起爆成本线」。
# 任意后续交易日：收盘突破(站稳)起爆成本线 → 探龙一号买点。
# 细节：起爆当天量接近试盘当天量（可大可小，但不能小太多）→ 起爆量 >= 此比例 × 试盘量。
BREAKOUT_VOL_MIN_RATIO = 0.6   # 起爆量下限 = 0.6 × 试盘量（"不能小太多"的量化门槛）

# ============ 问财初筛池口径（超集安全，勿随意调大） ============
# 引擎真条件 = (量/昨量>3) OR (量/前5均量>2)，两支取并集。
# 问财"量比"口径 ≈ 量/前5日均量，且无法表达跨日"量>昨量3倍"（实测返回6只=解析失败）。
# 故池子用 量比>2（<= VOL_AVG5_MULT）完整覆盖"2倍5均"支；
# 残余漏斗：仅"量/昨>3 且 量/5均<=2"（昨日巨量）的极端个股，约占真信号1%量级。
L1_POOL_RATIO = 2.0

# ============ 收窄过滤（问财级预筛，策略性收窄，全部实测可解析） ============
NARROW_MARKET_CAP = (30, 500)   # 流通市值区间（亿），None 关闭
NARROW_TURNOVER = (1.5, 12.0)   # 换手率区间（%），None 关闭
NARROW_MA60 = True              # 股价站上60日均线
NARROW_GAIN20_CAP = 25.0        # 近20日涨跌幅上限（%），None 关闭


def narrow_items():
    """收窄条件逐条编译（顺序与实测一致，勿改措辞）。
    单条叠加在基础句后实测均可解析；多条组合句在含"或"的 L2 句上会解析崩坏，
    故 L2 收窄必须逐条查+本地交集，不得拼成一句。"""
    parts = []
    if NARROW_MARKET_CAP:
        parts.append(f"流通市值介于{NARROW_MARKET_CAP[0]}亿到{NARROW_MARKET_CAP[1]}亿")
    if NARROW_TURNOVER:
        parts.append(f"换手率介于{NARROW_TURNOVER[0]}%到{NARROW_TURNOVER[1]}%")
    if NARROW_MA60:
        parts.append("股价大于60日均线")
    if NARROW_GAIN20_CAP is not None:
        parts.append(f"近20日涨跌幅小于{NARROW_GAIN20_CAP:g}%")
    return parts


def narrow_text():
    """组合成一句（仅限不含'或'的 L1 句使用，实测可解析）。"""
    p = narrow_items()
    return ("，" + "，".join(p)) if p else ""


# ============ 报告展示 ============
TOP_N = 3
CONCEPT_SHOW = 4
REPORT_TITLE = "私募探龙一号筛选系统"


# ============ 输出 ============
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
