# -*- coding: utf-8 -*-
"""westock 日K 拉取封装：代码归一化 + 表格解析 + 重试
westock 真实输出列序(qfq)：date | open | last(=收盘) | high | low | volume | change_pct | turnover
调用方式用 `cd <WESTOCK_DIR> && ./westock`，规避符号链接路径解析坑。"""
import datetime
import json
import os
import re
import subprocess
import time

from config import PROBE_DAYS_BACK

WESTOCK_DIR = os.path.expanduser(os.path.expandvars(
    os.environ.get("WESTOCK_DIR", "$HOME/.local/bin")))   # 可被环境变量覆盖，支持 ~ / $HOME


def normalize(code):
    code = code.strip().upper()
    if code.startswith(("SH", "SZ", "BJ")):
        return code.lower()
    if "." in code:
        num, ext = code.split(".")
        prefix = {"SH": "sh", "SZ": "sz", "BJ": "bj"}.get(ext, ext.lower())
        return prefix + num
    return code.lower()


def parse(txt):
    """解析 westock 日K 文本。兼容真实 8 列输出：
    date | open | last | high | low | volume | change_pct | turnover
    last 列即当日收盘；change_pct 在第 7 列(f[6])。"""
    rows = []
    for line in txt.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        f = [x.strip() for x in line.strip("|").split("|")]
        if len(f) < 6:
            continue
        if not re.match(r"\d{4}-\d{2}-\d{2}", f[0]):
            continue
        try:
            rows.append({
                "date": f[0],
                "open": float(f[1]),
                "close": float(f[2]),          # westock 的 last 列即收盘
                "high": float(f[3]),
                "low": float(f[4]),
                "volume": float(f[5]),
                "amount": None,
                "change_pct": float(f[6]) if len(f) > 6 else None,
            })
        except (ValueError, IndexError):
            continue
    rows.sort(key=lambda r: r["date"])
    return rows


def fetch(code, start, end, retries=4):
    c = normalize(code)
    cmd = f'cd {WESTOCK_DIR} && ./westock kline {c} --period day --start {start} --end {end} --fq qfq'
    last_err = None
    for attempt in range(retries):
        try:
            proc = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
            rows = parse(proc.stdout)
            if rows:
                return rows
            last_err = "empty output"
        except Exception as e:  # noqa: BLE001
            last_err = e
        time.sleep(1 + attempt)
    raise RuntimeError(f"kline fetch failed {code}: {last_err}")


# ============ K线磁盘缓存（代码+日期） ============
# 同一只票当天被多数学员重复拉取（当日数据不变），缓存一次、全天复用，
# 省去重复拉取、提速、进一步防行情源限流。单进程同步模型下价值更大。
KL_CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache", "kline_window")
KL_CACHE_MAX_AGE_DAYS = int(os.environ.get("KL_CACHE_MAX_AGE_DAYS", "14"))


def _kl_cache_path(code, end_date):
    c = normalize(code)
    safe = re.sub(r'[^A-Za-z0-9]', '', c)
    return os.path.join(KL_CACHE_DIR, "%s_%s.json" % (safe, end_date))


def _kl_cache_get(code, end_date):
    p = _kl_cache_path(code, end_date)
    try:
        if os.path.exists(p):
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            if d.get("rows"):
                return d["rows"]
    except Exception:  # noqa: BLE001
        pass
    return None


def _kl_prune():
    """清理超过 KL_CACHE_MAX_AGE_DAYS 天的缓存文件，避免磁盘无限膨胀。"""
    try:
        if not os.path.isdir(KL_CACHE_DIR):
            return
        now = time.time()
        for fn in os.listdir(KL_CACHE_DIR):
            if not fn.endswith(".json"):
                continue
            fp = os.path.join(KL_CACHE_DIR, fn)
            try:
                if now - os.path.getmtime(fp) > KL_CACHE_MAX_AGE_DAYS * 86400:
                    os.remove(fp)
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        pass


def _kl_cache_set(code, end_date, rows):
    if not rows:
        return
    try:
        os.makedirs(KL_CACHE_DIR, exist_ok=True)
        with open(_kl_cache_path(code, end_date), "w", encoding="utf-8") as f:
            json.dump({"end_date": end_date, "rows": rows}, f, ensure_ascii=False)
        _kl_prune()
    except Exception:  # noqa: BLE001
        pass


def fetch_with_window(code, end_date=None):
    """拉取截止 end_date(默认今日) 的近 PROBE_DAYS_BACK 日K。
    end_date 用于盘后缓存：缓存某历史交易日的数据时，必须传到那天，否则末根K会被当成"今日"。
    命中代码+日期磁盘缓存则直接复用（当日数据不变），省去重复拉取、提速、防行情源限流。"""
    end = end_date or datetime.date.today().isoformat()
    cached = _kl_cache_get(code, end)
    if cached is not None:
        return cached
    start = (datetime.date.fromisoformat(end) - datetime.timedelta(days=PROBE_DAYS_BACK)).isoformat()
    rows = fetch(code, start, end)
    # 按 end_date 截断：westock 可能返回超出 end 的日期，截断后末根K才等于缓存目标日
    rows = [r for r in rows if r["date"] <= end]
    _kl_cache_set(code, end, rows)
    return rows
