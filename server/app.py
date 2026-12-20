# -*- coding: utf-8 -*-
"""试盘线筛选 · 零依赖 HTTP 服务（Python 标准库，无需 pip/Flask）

路由：
  GET  /             → 交互式页面（隐藏默认 Key + 搜索键 + 结果卡片）
  POST /api/search   → 实时筛选（带盘后 15:00 缓存逻辑）

用法：
  SHIPAN_PORT=8900 SHIPAN_MOCK=0 python3 app.py
  SHIPAN_MOCK=1 时走本地 fixture，不联网、不调 westock，便于本地预览/演示。
"""
import os
import sys
import json
import http.server
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline  # noqa: E402

MOCK = os.environ.get("SHIPAN_MOCK") == "1"
PORT = int(os.environ.get("SHIPAN_PORT", "8900"))  # 生产 nginx 反代 8900，默认即生产端口防误绑
BASE = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_payload(self):
        length = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            d = json.loads(raw) if raw.strip() else {}
            return d if isinstance(d, dict) else {}
        except Exception:
            return {}

    def do_GET(self):
        _path = urlparse(self.path).path
        if self.path.startswith("/api/"):
            if _path.rstrip("/") == "/api/watchlist":
                try:
                    qs = parse_qs(urlparse(self.path).query)
                    uid = (qs.get("uid") or [None])[0]
                    if uid:
                        items = pipeline.load_user_watch(uid)
                        data = pipeline.scan_tanlong(items=items, mock=MOCK,
                                                    persist=True, uid=uid)
                    else:
                        data = pipeline.scan_tanlong(mock=MOCK)
                    self._send(200, json.dumps(data, ensure_ascii=False))
                except Exception as e:  # noqa: BLE001
                    self._send(500, json.dumps({"error": str(e)}))
            else:
                self._send(404, json.dumps({"error": "not found"}))
            return
        idx = os.path.join(BASE, "index.html")
        if not os.path.exists(idx):
            self._send(500, "index.html missing")
            return
        self._send(200, open(idx, encoding="utf-8").read(), "text/html; charset=utf-8")

    def do_POST(self):
        route = self.path.rstrip("/")
        if route == "/api/search":
            payload = self._read_payload()
            key = payload.get("key") or None
            try:
                data = pipeline.run_pipeline(key=key, mock=MOCK)
                self._send(200, json.dumps(data, ensure_ascii=False))
            except Exception as e:  # noqa: BLE001
                # i问财 配额耗尽/网络异常：降级到最近一次缓存，避免硬报错
                try:
                    cached = pipeline.latest_cache_any()
                except Exception:
                    cached = None
                if cached:
                    cached = dict(cached)
                    cached["degraded"] = True
                    cached["degraded_note"] = "实时查询暂不可用（问财额度或网络异常），已展示最近一次缓存结果"
                    self._send(200, json.dumps(cached, ensure_ascii=False))
                else:
                    self._send(500, json.dumps({"error": str(e)}))
            return

        if route == "/api/watch":
            payload = self._read_payload()
            uid = (payload.get("uid") or "").strip()
            item = payload.get("item") or {}
            try:
                items = pipeline.add_user_watch(uid, item)
                self._send(200, json.dumps({"ok": True, "count": len(items),
                                            "items": items}, ensure_ascii=False))
            except Exception as e:  # noqa: BLE001
                self._send(500, json.dumps({"error": str(e)}))
            return

        if route == "/api/hold":
            payload = self._read_payload()
            uid = (payload.get("uid") or "").strip()
            code = payload.get("code") or ""
            holding = bool(payload.get("holding", True))
            price = payload.get("price")
            try:
                items = pipeline.set_user_holding(uid, code, holding, price)
                self._send(200, json.dumps({"ok": True, "count": len(items),
                                            "items": items}, ensure_ascii=False))
            except Exception as e:  # noqa: BLE001
                self._send(500, json.dumps({"error": str(e)}))
            return

        if route == "/api/unwatch":
            payload = self._read_payload()
            uid = (payload.get("uid") or "").strip()
            code = payload.get("code") or ""
            try:
                items = pipeline.remove_user_watch(uid, code)
                self._send(200, json.dumps({"ok": True, "count": len(items),
                                            "items": items}, ensure_ascii=False))
            except Exception as e:  # noqa: BLE001
                self._send(500, json.dumps({"error": str(e)}))
            return

        if route == "/api/tanlong":
            payload = self._read_payload()
            items = payload.get("items") or []
            try:
                data = pipeline.scan_tanlong(items=items, mock=MOCK, persist=False)
                self._send(200, json.dumps(data, ensure_ascii=False))
            except Exception as e:  # noqa: BLE001
                self._send(500, json.dumps({"error": str(e)}))
            return

        self._send(404, json.dumps({"error": "not found"}))

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"试盘线服务已启动 → http://0.0.0.0:{PORT}  (MOCK={MOCK})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
