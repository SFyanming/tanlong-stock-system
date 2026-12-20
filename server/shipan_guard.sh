#!/usr/bin/env bash
# shipan 后端保活守护（cron 每分钟调用）
# 目的：Python app.py 意外退出后，nginx 反代会返回 502；本脚本健康检查失败即自动拉起。
# 幂等 + 防并发：健康则直接退出；用 flock 避免上一次重启未结束时重复拉起。

LOCK="$HOME/shipan/.shipan_guard.lock"
exec 9>"$LOCK"
if command -v flock >/dev/null 2>&1; then
  flock -n 9 || exit 0
fi

health() { curl -sf --max-time 5 -o /dev/null http://127.0.0.1:8900/; }
health && exit 0

cd "$HOME/shipan" || exit 1
fuser -k 8900/tcp 2>/dev/null || true
sleep 1
SHIPAN_PORT=8900 WESTOCK_DIR="$HOME/.local/bin" nohup python3 app.py >> "$HOME/shipan/server.log" 2>&1 &
echo "$(date '+%F %T') 检测到服务异常，已自动拉起 shipan (pid=$!)" >> "$HOME/shipan/guard.log"
