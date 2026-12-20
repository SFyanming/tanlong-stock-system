# -*- coding: utf-8 -*-
"""试盘线筛选 · 服务端编排（每交易日 4 次缓存预热）

核心规则（用户定义）：
  - 每交易日 4 个时间点预热缓存：10:00 / 11:00 / 14:00 / 15:00。
  - 学员搜索时按「就近原则」取最近一次已生成的缓存（取 (时,分) <= 当前时刻的最后一个窗口）。
    例：13:30 搜索 → 取当日 11:00 缓存；14:10 搜索（14:00 尚未生成）→ 仍取 11:00 缓存；
        15:30 搜索 → 取当日 15:00 缓存；开盘前/节假日 → 取最近一个交易日的最新缓存。

缓存文件：cache/<YYYY-MM-DD>-10.json / -11.json / -14.json / -15.json
旧格式 cache/<YYYY-MM-DD>.json 与 -am.json/-pm.json 兼容读取。
命中顺序：当日已生成窗口（倒序，最近优先）→ 往前逐交易日（4 窗口 + 兼容 am/pm）；
若全无缓存，则实时跑一遍（首次部署或缓存冷启动时）。
"""
import os
import re
import sys
import json
import datetime

# 让本模块能 import 到 shipan-system 根目录的引擎/问财/行情代码
SHIPAN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SHIPAN_DIR not in sys.path:
    sys.path.insert(0, SHIPAN_DIR)

from config import get_iwencai_key, BREAKOUT_VOL_MIN_RATIO   # noqa: E402
from iwencai_client import query_codes                  # noqa: E402
from engine import run                                   # noqa: E402
from main import L2_QUERY, narrow_l2_locally             # noqa: E402
import kline_fetcher                                     # noqa: E402
from tanlong import check_tanlong                        # noqa: E402

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache")
WATCHLIST_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watchlist.json")
FIXTURE = os.path.join(SHIPAN_DIR, "output", "shipan_2026-10-15.json")

# 节假日集合（按需追加，格式 "YYYY-MM-DD"）。周末由 is_trading_day 自动跳过。
HOLIDAYS = set()

# 每交易日 4 次预热窗口（就近原则取值）：10:00 / 11:00 / 14:00 / 15:00
SESSIONS = [("10", 10, 0), ("11", 11, 0), ("14", 14, 0), ("15", 15, 0)]
SESSION_RANK = {"10": 0, "11": 1, "14": 2, "15": 3, "am": 0, "pm": 1}


def is_trading_day(d):
    return d.weekday() < 5 and d.isoformat() not in HOLIDAYS


def effective_date(now=None):
    """返回应展示数据的交易日：15:00 前→上一交易日；15:00 后→当日（若交易日）。"""
    now = now or datetime.datetime.now()
    anchor = now.date() if now.hour >= 15 else now.date() - datetime.timedelta(days=1)
    d = anchor
    for _ in range(12):  # 最多回看两周，足够跨周末/假期
        if is_trading_day(d):
            return d
        d -= datetime.timedelta(days=1)
    return anchor


def cache_path(d):
    """旧格式缓存路径（兼容读取）。"""
    return os.path.join(CACHE_DIR, d.isoformat() + ".json")


def cache_file(d, sess):
    """分时段缓存路径：sess ∈ {"am","pm"}。"""
    return os.path.join(CACHE_DIR, d.isoformat() + "-" + sess + ".json")


def session_of(now=None):
    """当前就近时段：取 (时,分) <= now 的最后一个窗口标签；早于首个窗口(10:00)则取 "10"。"""
    now = now or datetime.datetime.now()
    hm = (now.hour, now.minute)
    chosen = SESSIONS[0][0]
    for label, h, m in SESSIONS:
        if (h, m) <= hm:
            chosen = label
        else:
            break
    return chosen


def _list_caches():
    """列出全部缓存，按 (日期, am<pm) 升序返回 [(date, sess, path)]。"""
    if not os.path.isdir(CACHE_DIR):
        return []
    out = []
    for f in os.listdir(CACHE_DIR):
        if not f.endswith(".json"):
            continue
        base = f[:-5]
        if len(base) > 11 and base[10] == "-" and base[11:] in SESSION_RANK:
            ds, sess = base[:10], base[11:]
        else:
            ds, sess = base, "pm"  # 旧格式视为盘后
        try:
            d = datetime.date.fromisoformat(ds)
        except Exception:
            continue
        out.append((d, sess, os.path.join(CACHE_DIR, f)))
    out.sort(key=lambda x: (x[0], SESSION_RANK.get(x[1], 1)))
    return out


def cache_candidates(now=None):
    """按就近优先级返回应尝试命中的 (date, sess) 候选列表。
    当日：列出所有已生成窗口 ((时,分) <= now)，按时间倒序（最近优先 = 就近）。
    往日：列出全部 4 个窗口 + 兼容旧 am/pm，同样倒序。"""
    now = now or datetime.datetime.now()
    today = now.date()
    hm = (now.hour, now.minute)
    cands = []
    if is_trading_day(today):
        for label, h, m in reversed(SESSIONS):
            if (h, m) <= hm:
                cands.append((today, label))
    d = today - datetime.timedelta(days=1)
    for _ in range(15):  # 最多回看两周，足够跨周末/假期
        if is_trading_day(d):
            for label, h, m in reversed(SESSIONS):
                cands.append((d, label))
            cands.append((d, "pm"))  # 兼容旧格式盘后缓存
            cands.append((d, "am"))
        d -= datetime.timedelta(days=1)
    return cands


effective_date_fn = effective_date  # 别名：避免被 run_pipeline 的同名参数遮蔽


def load_cache(d, sess=None):
    if sess is not None:
        p = cache_file(d, sess)
        if os.path.exists(p):
            try:
                return json.load(open(p, encoding="utf-8"))
            except Exception:
                return None
        return None
    p = cache_path(d)  # 旧格式
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding="utf-8"))
        except Exception:
            return None
    return None


def _load_json(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except Exception:
        return None


def latest_cache_any():
    """最近一次任意缓存（兜底：刚部署/历史缓存为空时，展示最近一次可用结果）。"""
    m = latest_cache_any_meta()
    return m[0] if m else None


def latest_cache_any_meta():
    """同 latest_cache_any，但返回 (data, date, sess) 或 None。"""
    for cd, sess, path in reversed(_list_caches()):
        data = _load_json(path)
        if data is not None:
            return data, cd, sess
    return None


def latest_cache_le(d):
    """最近一次 ≤ d 的缓存（用于冷启动回退，pm 优先于 am）。"""
    m = latest_cache_le_meta(d)
    return m[0] if m else None


def latest_cache_le_meta(d):
    """同 latest_cache_le，但返回 (data, date, sess) 或 None。"""
    for cd, sess, path in reversed(_list_caches()):
        if cd <= d:
            data = _load_json(path)
            if data is not None:
                return data, cd, sess
    return None


def _default_key_or(key):
    """学员未填自有 key（或保留默认掩码）时，用服务端默认 key。"""
    MASK = "sk-********************"
    if key and key.strip() and key.strip() != MASK:
        os.environ["IWENCAI_API_KEY"] = key.strip()
        return key.strip()
    return get_iwencai_key()


def _load_fixture():
    if os.path.exists(FIXTURE):
        d = json.load(open(FIXTURE, encoding="utf-8"))
        # 富化：注入探龙一号所需字段（演示用合成，真实运行由引擎给出）
        for r in d.get("logic2", []):
            if "cost_price" not in r or r.get("cost_price") is None:
                r["cost_price"] = r.get("close")
            if "probe_volume" not in r or r.get("probe_volume") is None:
                r["probe_volume"] = int((r.get("vol_ratio") or 1) * 1_000_000)
        return d
    return {"date": "2026-10-15", "logic2": [], "failed": [],
            "pool_count": 0, "mock": True}


# ============ 自选持仓（学员观察池） ============
def load_watchlist():
    if os.path.exists(WATCHLIST_FILE):
        try:
            return json.load(open(WATCHLIST_FILE, encoding="utf-8"))
        except Exception:
            return []
    return []


def save_watchlist(items):
    os.makedirs(os.path.dirname(WATCHLIST_FILE), exist_ok=True)
    json.dump(items, open(WATCHLIST_FILE, "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)


def add_watch(item):
    items = load_watchlist()
    code = (item or {}).get("code")
    if not code:
        return items
    if any(x.get("code") == code for x in items):
        return items          # 已存在，不重复添加
    rec = {
        "code": code,
        "name": item.get("name", "?"),
        "concept": item.get("concept", "-"),
        "probe_date": item.get("probe_date"),
        "cost_price": item.get("cost_price"),       # 起爆成本价（试盘日收盘，锁定不变）
        "probe_volume": item.get("probe_volume"),   # 试盘日成交量（起爆量比对基准）
        "added_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    items.append(rec)
    save_watchlist(items)
    return items


def set_holding(code, holding=True, price=None):
    """标记/取消「已买」。
    holding=True：记录买入时间 + 参考买价（标记时的当前收盘价，可空）。
    无论是否触发探龙一号买点，学员实际买入后都可标记，系统转入持仓监测（卖出判断为主）。"""
    items = load_watchlist()
    for it in items:
        if it.get("code") == code:
            if holding:
                it["holding"] = True
                it["bought_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
                if price is not None:
                    try:
                        it["bought_price"] = round(float(price), 2)
                    except (TypeError, ValueError):
                        pass
            else:
                it.pop("holding", None)
                it.pop("bought_at", None)
                it.pop("bought_price", None)
            break
    save_watchlist(items)
    return items


def remove_watch(code):
    items = [x for x in load_watchlist() if x.get("code") != code]
    save_watchlist(items)
    return items

# ============ 自选持仓：按 uid 隔离的服务器端存储（方案B，加入即持续关注） ============
def _safe_uid(uid):
    """仅允许字母数字与 _-，最长40，防止路径穿越。"""
    if not uid:
        return None
    safe = re.sub(r'[^A-Za-z0-9_\-]', '', str(uid))[:40]
    return safe or None

def user_watch_path(uid):
    safe = _safe_uid(uid)
    if not safe:
        raise ValueError("invalid uid")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "watch_" + safe + ".json")

def load_user_watch(uid):
    p = user_watch_path(uid)
    if os.path.exists(p):
        try:
            return json.load(open(p, encoding="utf-8"))
        except Exception:
            return []
    return []

def save_user_watch(uid, items):
    p = user_watch_path(uid)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(items, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

def add_user_watch(uid, item):
    items = load_user_watch(uid)
    code = (item or {}).get("code")
    if not code:
        return items
    if any(x.get("code") == code for x in items):
        return items
    rec = {
        "code": code,
        "name": item.get("name", "?"),
        "concept": item.get("concept", "-"),
        "probe_date": item.get("probe_date"),
        "cost_price": item.get("cost_price"),
        "probe_volume": item.get("probe_volume"),
        "added_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    items.append(rec)
    save_user_watch(uid, items)
    return items

def set_user_holding(uid, code, holding=True, price=None):
    items = load_user_watch(uid)
    for it in items:
        if it.get("code") == code:
            if holding:
                it["holding"] = True
                it["bought_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
                if price is not None:
                    try:
                        it["bought_price"] = round(float(price), 2)
                    except (TypeError, ValueError):
                        pass
            else:
                it.pop("holding", None)
                it.pop("bought_at", None)
                it.pop("bought_price", None)
            break
    save_user_watch(uid, items)
    return items

def remove_user_watch(uid, code):
    items = [x for x in load_user_watch(uid) if x.get("code") != code]
    save_user_watch(uid, items)
    return items



def _mock_tanlong(it):
    """MOCK 模式：合成探龙一号扫描结果（确定性，便于演示）。"""
    code = it.get("code", "")
    try:
        num = int(code)
    except Exception:
        num = 0
    cp = it.get("cost_price") or 10.0
    pv = it.get("probe_volume") or 1_000_000
    if num % 2 == 0:
        tc = round(cp * 1.06, 2)
        vr = 1.15
        return {"status": "tanlong", "trigger_date": "2026-10-15",
                "trigger_close": tc, "cost_price": cp, "probe_volume": pv,
                "above_pct": 6.0, "vol_ratio": vr, "vol_ok": True,
                "note": (f"探龙一号买点：2026-10-15 收盘 {tc} 突破起爆成本线 "
                         f"({cp})，且量能达标（起爆量/试盘量={vr} "
                         f"≥ {BREAKOUT_VOL_MIN_RATIO}），可列入买点观察。")}
    tc = round(cp * 0.97, 2)
    vr = 0.82
    return {"status": "watching", "trigger_date": "2026-10-15",
            "trigger_close": tc, "cost_price": cp, "probe_volume": pv,
            "above_pct": -3.0, "vol_ratio": vr, "vol_ok": False,
            "note": (f"未突破起爆成本线（收 {tc} / 成本线 {cp}，"
                     f"距成本线 -3.00%），继续观察。")}


def ensure_mock_watchlist():
    """MOCK 模式：若自选为空，用 fixture 前两只自动播种，便于演示监测面板。"""
    items = load_watchlist()
    if items:
        return items
    d = _load_fixture()
    for r in d.get("logic2", [])[:2]:
        add_watch(r)
    return load_watchlist()


SELL_JS = "/home/ubuntu/shipan/sell_calc.js"   # node 包装器（sell_engine.js 原样运行）


def _eastmoney_kline(code, count=640, fq="qfq"):
    """东方财富 push2his 长窗口日K —— 腾讯 ifzq 被 WAF 拦截后的主源。
    返回 [{date,open,close,high,low,volume}...] 升序；volume 统一为股（东财原始单位是手）。"""
    import requests
    c = kline_fetcher.normalize(code)
    mkt = "1" if c.startswith("sh") else "0"
    secid = mkt + "." + c[2:]
    fqt = "0" if c == "sh000001" else ("1" if fq == "qfq" else "0")
    url = ("https://push2his.eastmoney.com/api/qt/stock/kline/get"
           "?secid=%s&fields1=f1,f2,f3,f4,f5,f6"
           "&fields2=f51,f52,f53,f54,f55,f56&klt=101&fqt=%s&beg=0&end=20500101&lmt=%d"
           % (secid, fqt, count))
    d = requests.get(url, timeout=20, headers={
        "User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"}).json()
    kl = (d.get("data") or {}).get("klines") or []
    if not kl:
        raise RuntimeError("eastmoney kline empty: %s" % c)
    out = []
    for row in kl:
        f = row.split(",")
        out.append({"date": f[0], "open": float(f[1]), "close": float(f[2]),
                    "high": float(f[3]), "low": float(f[4]),
                    "volume": float(f[5]) * 100.0})  # 手 → 股
    out.sort(key=lambda r: r["date"])
    return out[-count:]


def _ifzq_kline(code, count=640, fq="qfq"):
    """腾讯 ifzq 长窗口日K（兜底源，2026-10-22 起服务器 IP 被 WAF 501 拦截）。"""
    import requests
    c = kline_fetcher.normalize(code)
    url = ("https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=%s,day,,,%d,%s"
           % (c, count, fq))
    d = requests.get(url, timeout=20).json()["data"][c]
    arr = None
    for key in (c + fq, ("qfqday" if fq == "qfq" else None), c, "day"):
        if key and isinstance(d.get(key), list) and d[key]:
            arr = d[key]
            break
    if not arr:
        raise RuntimeError("tencent kline empty: %s" % c)
    out = []
    for row in arr:
        out.append({"date": row[0], "open": float(row[1]), "close": float(row[2]),
                    "high": float(row[3]), "low": float(row[4]), "volume": float(row[5])})
    out.sort(key=lambda r: r["date"])
    return out


def _sina_kline(code, count=640, fq="qfq"):
    """新浪日K（不复权）—— 第三源：东财被限频、腾讯被 WAF 时顶上。自洽用于 EMA/MACD 类信号。"""
    import requests
    c = kline_fetcher.normalize(code)
    url = ("https://quotes.sina.cn/cn/api/json_v2.php/CN_MarketDataService.getKLineData"
           "?symbol=%s&scale=240&ma=no&datalen=%d" % (c, min(count, 1023)))
    d = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"}).json()
    if not isinstance(d, list) or not d:
        raise RuntimeError("sina kline empty: %s" % c)
    out = [{"date": r["day"], "open": float(r["open"]), "close": float(r["close"]),
            "high": float(r["high"]), "low": float(r["low"]), "volume": float(r["volume"])}
           for r in d]
    out.sort(key=lambda r: r["date"])
    return out[-count:]


_KLINE_CACHE = {}     # (code,count,fq) -> (ts, rows)；进程内缓存
_KLINE_PACE = [0.0]   # 上次出站请求时刻：全局限速，防东财限频
DISK_KLINE_DIR = os.path.join(CACHE_DIR, "kline")  # 磁盘缓存：双源全挂时兜底


def _paced_sleep():
    import time as _t
    gap = _t.time() - _KLINE_PACE[0]
    if gap < 1.0:
        _t.sleep(1.0 - gap)
    _KLINE_PACE[0] = _t.time()


def _disk_kline_load(code, count, fq):
    try:
        p = os.path.join(DISK_KLINE_DIR, "%s_%s_%d.json" % (code, fq, count))
        if os.path.exists(p):
            return json.load(open(p, encoding="utf-8"))["rows"]
    except Exception:  # noqa: BLE001
        pass
    return None


def _disk_kline_save(code, count, fq, rows):
    try:
        os.makedirs(DISK_KLINE_DIR, exist_ok=True)
        p = os.path.join(DISK_KLINE_DIR, "%s_%s_%d.json" % (code, fq, count))
        json.dump({"ts": datetime.datetime.now().isoformat(), "rows": rows},
                  open(p, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception:  # noqa: BLE001
        pass


def _tencent_kline(code, count=640, fq="qfq"):
    """sell-engine 长窗口日K，四层防护：
    进程内缓存(5min) → 东财(2次退避重试) → 新浪 → 腾讯ifzq → 磁盘缓存兜底。"""
    import time as _t
    key = (code, count, fq)
    now = _t.time()
    hit = _KLINE_CACHE.get(key)
    if hit and now - hit[0] < 300:
        return hit[1]
    last_err = None
    for i in range(2):  # 东财：退避重试 2 次
        try:
            _paced_sleep()
            rows = _eastmoney_kline(code, count, fq)
            _KLINE_CACHE[key] = (now, rows)
            _disk_kline_save(code, count, fq, rows)
            return rows
        except Exception as e:  # noqa: BLE001
            last_err = e
            _t.sleep(1.0 * (i + 1))
    for fetcher in (_sina_kline, _ifzq_kline):  # 备源各试一次
        try:
            _paced_sleep()
            rows = fetcher(code, count, fq)
            _KLINE_CACHE[key] = (now, rows)
            _disk_kline_save(code, count, fq, rows)
            return rows
        except Exception as e:  # noqa: BLE001
            last_err = e
    stale = _disk_kline_load(code, count, fq) or (hit[1] if hit else None)
    if stale:
        return stale
    raise last_err


def _fetch_idx_map():
    """上证指数日收盘映射（sell-engine ③主力脉动 ST 16 态需要）。失败返回 None（引擎自动降级 8 态）。"""
    try:
        rows = _tencent_kline("sh000001", 640, fq="")
        return {r["date"]: r["close"] for r in rows}
    except Exception:  # noqa: BLE001
        return None


def sell_calc(rows, idx_map=None):
    """调用 sell-engine.js（node 子进程，逐字原样）计算离场侧六信号。
    返回 {items,n,org,pend,total,grade}；数据不足返回 {pend:True}；异常返回 None。"""
    import subprocess
    try:
        payload = {"rows": [{k: r[k] for k in ("date", "open", "close", "high", "low", "volume")}
                            for r in rows if r.get("date")]}
        if idx_map:
            payload["idx"] = idx_map
        proc = subprocess.run(["node", SELL_JS], input=json.dumps(payload),
                              capture_output=True, text=True, timeout=30,
                              cwd=os.path.dirname(SELL_JS))
        if proc.returncode != 0:
            return None
        d = json.loads(proc.stdout)
        return d if d else None
    except Exception:  # noqa: BLE001
        return None


def scan_tanlong(items=None, mock=False, persist=True, uid=None):
    """对自选池逐只扫描探龙一号。返回带 tanlong 状态的完整列表。

    注意：卖点（离场六信号）不再在此处计算——避免在服务器端发起行情 HTTP
    请求（腾讯云服务器 IP 会被行情源 WAF 限流，导致所有持仓卖点卡在「计算中」）。
    改由前端学员浏览器直连行情源 + 本地运行 sell-engine 计算，彻底避开服务器 IP 限流。
    因此 merged["sell"] 固定为 None，前端拿到后用本地行情实时填充。
    """
    if items is None:
        items = load_watchlist()
    if mock and not items:
        ensure_mock_watchlist()
        items = load_watchlist()
    corrected = False
    out = []
    for it in items:
        if mock:
            res = _mock_tanlong(it)
        else:
            try:
                rows = kline_fetcher.fetch_with_window(it["code"])
                # 成本价校正：起爆成本价 = 试盘日「真实收盘价」（试盘量同理）。
                # 午盘缓存加入自选时锁定的是 11:30 盘中快照价，与当日真实收盘有偏差，
                # 这里用 K 线里试盘日的真实数据回写，保证成本线口径正确。
                probe_date = it.get("probe_date")
                if probe_date and rows:
                    pb = next((r for r in rows if r["date"] == probe_date), None)
                    if pb and (it.get("cost_price") != pb["close"]
                               or it.get("probe_volume") != pb["volume"]):
                        it["cost_price"] = pb["close"]
                        it["probe_volume"] = pb["volume"]
                        it["cost_corrected"] = True
                        corrected = True
                res = check_tanlong(rows, it.get("cost_price"),
                                    it.get("probe_volume"), probe_date)
            except Exception as e:  # noqa: BLE001
                res = {"status": "watching", "note": f"扫描失败：{e}"}
        merged = dict(it)
        merged["tanlong"] = res
        merged["sell"] = None  # 卖点交前端学员浏览器本地计算
        out.append(merged)
    if corrected and persist:
        try:
            if uid:
                save_user_watch(uid, items)  # 按 uid 隔离持久化（客户端/服务端隔离模式）
            else:
                save_watchlist(items)  # 旧共享池模式兜底
        except Exception:  # noqa: BLE001
            pass
    return out


def run_pipeline(key=None, effective_date=None, mock=False, now=None):
    """执行筛选。返回与静态看板同构的 dict。"""
    now = now or datetime.datetime.now()
    eff = effective_date if effective_date is not None else effective_date_fn(now)

    if mock:
        data = _load_fixture()
        data["cached"] = True
        data["mock"] = True
        data["effective_date"] = eff.isoformat()
        data["now"] = now.strftime("%Y-%m-%d %H:%M")
        return data

    # 1) 缓存命中：每交易日 11:30 午盘（am）/ 15:00 盘后（pm）各一次，按优先级找
    for cd, sess in cache_candidates(now):
        c = load_cache(cd, sess)
        if c:
            c = dict(c)
            c["cached"] = True
            c["session"] = sess
            c["cache_date"] = cd.isoformat()
            c["effective_date"] = cd.isoformat()
            c["now"] = now.strftime("%Y-%m-%d %H:%M")
            return c

    # 2) 冷启动回退：用最近一次已有缓存（≤ effective_date）
    m2 = latest_cache_le_meta(eff)
    if m2:
        c2, cd2, sess2 = m2
        c2 = dict(c2)
        c2["cached"] = True
        c2["session"] = sess2
        c2["cache_date"] = cd2.isoformat()
        c2["effective_date"] = cd2.isoformat()
        c2["now"] = now.strftime("%Y-%m-%d %H:%M")
        c2["note"] = "当前时段缓存尚未生成，已展示最近一次缓存"
        return c2

    # 2.5) 仍无 ≤effective_date 的缓存（刚部署/历史为空）：兜底展示最近一次任意缓存
    m3 = latest_cache_any_meta()
    if m3:
        c3, cd3, sess3 = m3
        c3 = dict(c3)
        c3["cached"] = True
        c3["session"] = sess3
        c3["cache_date"] = cd3.isoformat()
        c3["effective_date"] = cd3.isoformat()
        c3["now"] = now.strftime("%Y-%m-%d %H:%M")
        c3["note"] = "实时查询暂不可用，已展示最近一次可用缓存"
        return c3

    # 3) 全无缓存 → 实时跑（通常在刚部署后的首个搜索，或 cron 未覆盖时）
    data = run_live(key=key, now=now, eff=eff)
    return data


def run_live(key=None, now=None, eff=None, sess=None):
    """强制实时筛选一遍并写入当前就近时段缓存（10/11/14/15）。cron 预热也走这里。
    sess 可显式指定（手动回填某窗口）；缺省按当前时间就近判断。"""
    now = now or datetime.datetime.now()
    eff = eff if eff is not None else effective_date_fn(now)
    sess = sess if sess is not None else session_of(now)
    _default_key_or(key)
    l2_raw, _ = query_codes(L2_QUERY)
    l2_direct = narrow_l2_locally(l2_raw)
    l2_out, failed = run(l2_direct, end_date=now.date().isoformat())
    data = {
        "date": now.date().isoformat(),
        "logic2": l2_out,
        "failed": failed,
        "pool_count": len(l2_direct),
        "cached": False,
        "session": sess,
        "cache_date": now.date().isoformat(),
        "effective_date": eff.isoformat(),
        "now": now.strftime("%Y-%m-%d %H:%M"),
    }
    os.makedirs(CACHE_DIR, exist_ok=True)
    json.dump(data, open(cache_file(now.date(), sess), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    return data


if __name__ == "__main__":
    d = effective_date()
    print("effective_date =", d, "| 交易日?", is_trading_day(d))
