import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engine import run

# 已知近10日有试盘线（2026-10-15快照）：002149(10-08) 600550(10-12) 601808(10-14) 603086(10-08)
# 600519 贵州茅台 预期不命中
l1 = [
    {"code": "002149.SZ", "name": "西部材料", "concept": "军工"},
    {"code": "600550.SH", "name": "保变电气", "concept": "电网"},
    {"code": "601808.SH", "name": "中海油服", "concept": "油服"},
    {"code": "603086.SH", "name": "先达股份", "concept": "农业"},
    {"code": "600519.SH", "name": "贵州茅台", "concept": "白酒"},
]
l1_out, l2_out, failed = run(l1, [])
print("=== Logic 1 命中 %d 只 ===" % len(l1_out))
for r in l1_out:
    print(f"  {r['code']} {r['name']} | 试盘日 {r['probe_date']} | 量比 {r['vol_ratio']} | 量/前5均 {r['vol_avg5']} | 涨 {r['chg']}% | 收 {r['close']}/21线 {r['ma21']}")
print("=== Logic 2 命中 %d 只 ===" % len(l2_out))
print("=== 拉取失败 ===", failed)
