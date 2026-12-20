# -*- coding: utf-8 -*-
"""每个交易日预热缓存 4 次（crontab 调用）：
  - 10:00 → 上午缓存 cache/YYYY-MM-DD-10.json
  - 11:00 → 上午缓存 cache/YYYY-MM-DD-11.json
  - 14:00 → 下午缓存 cache/YYYY-MM-DD-14.json
  - 15:00 → 收盘缓存 cache/YYYY-MM-DD-15.json
非交易日 / 缓存已存在，则安全跳过（幂等）。

可选命令行参数 10 / 11 / 14 / 15：显式指定会话（用于手动回填），
缺省时按当前时间就近判断（取 (时,分) <= 当前时刻的最后一个窗口）。"""
import os
import sys
import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pipeline  # noqa: E402


SESS_LABELS = ("10", "11", "14", "15")  # 4 个预热窗口标签
SESS_LABEL_TEXT = {"10": "上午 10:00", "11": "上午 11:00", "14": "下午 14:00", "15": "下午 15:00"}

def main():
    # 可选参数 10/11/14/15：显式指定会话（手动回填）；缺省按当前时间就近判断
    sess = None
    if len(sys.argv) > 1 and sys.argv[1] in SESS_LABELS:
        sess = sys.argv[1]
    now = datetime.datetime.now()
    if not pipeline.is_trading_day(now.date()):
        print("非交易日，跳过")
        return
    if sess is None:
        sess = pipeline.session_of(now)
    label = SESS_LABEL_TEXT.get(sess, sess)
    p = pipeline.cache_file(now.date(), sess)
    if os.path.exists(p):
        print("缓存已存在，跳过:", now.date().isoformat(), label)
        return
    data = pipeline.run_live(key=None, now=now, sess=sess)
    print("缓存已生成:", now.date().isoformat(), label,
          "| 候选池", data.get("pool_count"),
          "| 当日试盘", len(data.get("logic2", [])),
          "| 失败", len(data.get("failed", [])))


if __name__ == "__main__":
    main()
