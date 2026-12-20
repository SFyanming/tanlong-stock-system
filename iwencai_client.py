# -*- coding: utf-8 -*-
"""问财 API 封装：自动重试 + 分页拉全 + 统一返回 {code,name,concept}"""
import json
import os
import secrets
import time
import urllib.request

from config import IWENCAI_URL, get_iwencai_key


def _headers():
    return {
        "Authorization": f"Bearer {get_iwencai_key()}",
        "Content-Type": "application/json",
        "X-Claw-Call-Type": "normal",
        "X-Claw-Skill-Id": "hithink-astock-selector",
        "X-Claw-Skill-Version": "1.0.0",
        "X-Claw-Plugin-Id": "none",
        "X-Claw-Plugin-Version": "none",
        "X-Claw-Trace-Id": secrets.token_hex(32),
    }


def ask(query, limit=200, page=1, timeout=40, retries=3):
    payload = {"query": query, "page": str(page), "limit": str(limit),
               "is_cache": "1", "expand_index": "true"}
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                IWENCAI_URL, data=json.dumps(payload).encode("utf-8"),
                headers=_headers(), method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(1.5 + attempt * 2)
    raise RuntimeError(f"问财请求失败 {retries} 次: {last_err}")


def query_codes(query, max_limit=200):
    all_data, page, total = [], 1, None
    while True:
        d = ask(query, limit=max_limit, page=page)
        data = d.get("datas", []) or []
        if total is None:
            total = d.get("code_count", 0)
        if not data:
            break
        all_data.extend(data)
        if len(all_data) >= total or len(data) < max_limit:
            break
        page += 1
        time.sleep(0.4)
    out = []
    for it in all_data:
        code = str(it.get("股票代码", "")).strip()
        if not code:
            continue
        name = it.get("股票简称", "?")
        conc = it.get("所属概念", "-")
        if isinstance(conc, list):
            conc = "、".join(str(x) for x in conc)
        out.append({"code": code, "name": name, "concept": conc or "-"})
    return out, (total or len(out))
