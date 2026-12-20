#!/usr/bin/env bash
# 部署到腾讯云轻量服务器（ubuntu 非 root）。零依赖（仅标准库），无需 pip。
#
# 前置：本脚本所在的目录里已包含完整运行时文件
#       （app.py pipeline.py cron_warm.py run.sh config.py engine.py
#        iwencai_client.py kline_fetcher.py main.py tanlong.py report.py index.html sell_engine.js sell_calc.js cache/ shipan_guard.sh）
# 用法（在服务器上、解压后的目录内执行）： bash deploy_tencent.sh
set -e

SRC="$(cd "$(dirname "$0")" && pwd)"   # 脚本所在目录（即解压后的运行时目录）
TARGET="${SHIPAN_TARGET:-$HOME/shipan}"
WESTOCK_DIR="${WESTOCK_DIR:-$HOME/.local/bin}"
PY="$(command -v python3 || command -v python)"

echo "==> 1/6 同步服务端代码到 $TARGET"
mkdir -p "$TARGET"
# 运行时所需全部文件（显式列出，避免漏拷模块）
FILES="app.py pipeline.py cron_warm.py run.sh config.py engine.py iwencai_client.py kline_fetcher.py main.py tanlong.py report.py index.html sell_engine.js sell_calc.js shipan_guard.sh"
for f in $FILES; do
  if [ -f "$SRC/$f" ]; then
    cp "$SRC/$f" "$TARGET/"
  else
    echo "    ⚠ 缺少 $f（运行时将报错），请确认打包完整"
  fi
done
mkdir -p "$TARGET/cache"
touch "$TARGET/cache/.keep"
echo "    复制完成"

echo "==> 2/6 校验 Python"
"$PY" -c "import sys; print('    python', sys.version.split()[0])"

echo "==> 3/6 配置默认 i问财 Key（服务端持有，前端不暴露）"
if [ -z "$IWENCAI_API_KEY" ] && [ ! -f "$HOME/.workbuddy/iwencai_key" ]; then
  echo "    ⚠ 未检测到 IWENCAI_API_KEY 或 ~/.workbuddy/iwencai_key"
  echo "    请在 ~/.bashrc 写入： export IWENCAI_API_KEY='sk-你的key'"
  echo "    或在 $HOME/.workbuddy/iwencai_key 写入 key 后重试。"
else
  echo "    Key 已就绪"
fi

echo "==> 4/6 加入 crontab（每交易日 4 次预热：10:00 / 11:00 / 14:00 / 15:00）"
# 关键：先一次性剔除所有旧的 cron_warm.py 行，再写入 4 个窗口，避免互相覆盖
( crontab -l 2>/dev/null | grep -v "cron_warm.py"; \
  echo "0 10 * * 1-5 cd $TARGET && $PY $TARGET/cron_warm.py 10 >> $TARGET/cron.log 2>&1"; \
  echo "0 11 * * 1-5 cd $TARGET && $PY $TARGET/cron_warm.py 11 >> $TARGET/cron.log 2>&1"; \
  echo "0 14 * * 1-5 cd $TARGET && $PY $TARGET/cron_warm.py 14 >> $TARGET/cron.log 2>&1"; \
  echo "0 15 * * 1-5 cd $TARGET && $PY $TARGET/cron_warm.py 15 >> $TARGET/cron.log 2>&1" ) | crontab -
echo "    已写入: 4 窗口 10:00 / 11:00 / 14:00 / 15:00"

# 保活已改由 systemd 托管（shipan.service, Restart=always + MemoryMax），不再用 cron 保活
( crontab -l 2>/dev/null | grep -v "shipan_guard.sh" ) | crontab -

echo "==> 5/6 启动服务（systemd 托管：崩溃/重启自动拉起 + 内存上限）"
cd "$TARGET"
export SHIPAN_PORT="${SHIPAN_PORT:-8900}"
export WESTOCK_DIR="$WESTOCK_DIR"
sudo tee /etc/systemd/system/shipan.service > /dev/null <<UNIT
[Unit]
Description=Shipan Tanlong Backend (私募探龙一号)
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=$TARGET
Environment=SHIPAN_PORT=$SHIPAN_PORT
Environment=WESTOCK_DIR=$WESTOCK_DIR
ExecStart=$PY $TARGET/app.py
Restart=always
RestartSec=3
MemoryHigh=512M
MemoryMax=768M

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable shipan.service 2>/dev/null || true
fuser -k ${SHIPAN_PORT}/tcp 2>/dev/null || true
sudo systemctl restart shipan.service
sleep 3
if [ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:${SHIPAN_PORT}/ 2>/dev/null)" = "200" ]; then
  echo "    ✅ 服务已启动: http://127.0.0.1:${SHIPAN_PORT}"
else
  echo "    ❌ 启动自检失败，请查看 $TARGET/server.log"
fi

echo ""
echo "可选：用 nginx 反代到域名（如 shipan.yanming.site），示例："
cat <<'NGINX'
server {
    listen 80;
    server_name shipan.yanming.site;
    location / {
        proxy_pass http://127.0.0.1:8900;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
NGINX
echo "部署完成。本服务为独立后端 + 交互前端，含『加入自选 / 探龙监测』功能。"
