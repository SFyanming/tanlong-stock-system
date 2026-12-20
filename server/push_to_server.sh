#!/usr/bin/env bash
# 在【你的 Mac 终端】运行此脚本：本地重建自包含部署包 → 上传腾讯云 → 解压部署拉起。
# 自动从当前源码目录打包，无需手工预打包；源码改动后直接重跑本脚本即可。
set -e

HOST="${SHIPAN_HOST:-ubuntu@你的服务器IP}"   # 或 export SHIPAN_HOST=ubuntu@x.x.x.x
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"   # shipan-system/server
ROOT="$(dirname "$SCRIPT_DIR")"              # shipan-system
STAGE="$(mktemp -d)"
TARBALL="$SCRIPT_DIR/shipan-deploy.tar.gz"

echo "==> 0/3 本地重建自包含部署包"
# 注意：watchlist.json 是服务器上的学员实时数据，不随部署包覆盖。
for f in app.py pipeline.py cron_warm.py run.sh index.html deploy_tencent.sh DEPLOY.md push_to_server.sh shipan_guard.sh; do
  [ -f "$SCRIPT_DIR/$f" ] && cp "$SCRIPT_DIR/$f" "$STAGE/" || echo "  ⚠ 缺少 $f"
done
for f in config.py engine.py iwencai_client.py kline_fetcher.py main.py tanlong.py report.py; do
  [ -f "$ROOT/$f" ] && cp "$ROOT/$f" "$STAGE/" || echo "  ⚠ 缺少 $f"
done
mkdir -p "$STAGE/cache" && touch "$STAGE/cache/.keep"
tar czf "$TARBALL" -C "$STAGE" .
echo "    包已生成: $TARBALL ($(du -h "$TARBALL" | cut -f1))"

echo "==> 1/3 上传到服务器"
scp -o StrictHostKeyChecking=no "$TARBALL" "$HOST:/tmp/shipan-deploy.tar.gz"

echo "==> 2/3 远程解压并部署"
ssh -o StrictHostKeyChecking=no "$HOST" bash -s <<REMOTE
set -e
REMOTE_DIR=\$HOME/shipan_deploy
rm -rf \$REMOTE_DIR && mkdir -p \$REMOTE_DIR
tar xzf /tmp/shipan-deploy.tar.gz -C \$REMOTE_DIR
cd \$REMOTE_DIR
bash deploy_tencent.sh
REMOTE

echo "==> 3/3 完成"
echo "服务已部署到服务器后台（端口 8080，可按 deploy_tencent.sh 末尾 nginx 示例做域名反代）。"
