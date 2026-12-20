#!/usr/bin/env bash
# 本地 / 服务器启动脚本
set -e
cd "$(dirname "$0")"
export SHIPAN_PORT="${SHIPAN_PORT:-8080}"
export SHIPAN_MOCK="${SHIPAN_MOCK:-0}"
PY="$(command -v python3 || command -v python)"
echo "启动试盘线服务 (PORT=$SHIPAN_PORT MOCK=$SHIPAN_MOCK) ..."
exec "$PY" app.py
