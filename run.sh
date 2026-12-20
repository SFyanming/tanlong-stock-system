#!/bin/bash
# 试盘筛选系统 · 一键运行（非交易日自动跳过）
cd "$(dirname "$0")" || exit 1
python3 main.py
