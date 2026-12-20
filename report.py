# -*- coding: utf-8 -*-
"""报告生成：HTML(主交付物) + Markdown(归档/微信)"""
from config import TOP_N, CONCEPT_SHOW, REPORT_TITLE


def _tags(concept):
    if not concept or concept == "-":
        return "-"
    parts = [c.strip() for c in str(concept).split("、") if c.strip()][:CONCEPT_SHOW]
    return " ".join(f'<span class="tag">{c}</span>' for c in parts)


def _rows_html(rows):
    if not rows:
        return '<p class="note">本档本次无命中。</p>'
    out = ['<table><thead><tr><th>#</th><th>代码/名称</th><th>试盘日</th>'
           '<th>量比</th><th>量/前5均</th><th>涨跌幅</th><th>收盘/21线</th>'
           '<th>起爆成本线</th><th>核心概念</th></tr></thead><tbody>']
    for i, r in enumerate(rows, 1):
        star = ' <span class="star">⭐</span>' if i <= TOP_N else ''
        cls = ' class="top3"' if i <= TOP_N else ''
        out.append(
            f'<tr{cls}><td>{i}{star}</td>'
            f'<td><b>{r["code"]}</b><br>{r["name"]}</td>'
            f'<td class="k">{r["probe_date"]}</td>'
            f'<td class="k">{r["vol_ratio"]}×</td>'
            f'<td>{r["vol_avg5"]}×</td>'
            f'<td>{r["chg"]:.2f}%</td>'
            f'<td>{r["close"]} / {r["ma21"]}</td>'
            f'<td class="k">{r.get("cost_price")}</td>'
            f'<td>{_tags(r["concept"])}</td></tr>')
    out.append('</tbody></table>')
    return "".join(out)


def build_html(date_str, l2, failed, l2_count):
    top = _rows_html(l2)
    fail_note = ("拉取失败 %d 只：" % len(failed)) + "、".join(failed) if failed else "拉取失败 0 只。"
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{REPORT_TITLE}</title>
<style>
:root{{--red:#e23a0e;--orange:#ff6a00;--cream:#fff7ee;--ink:#222}}
*{{box-sizing:border-box}}
body{{margin:0;font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;background:#fafafa;color:var(--ink)}}
.hero{{background:linear-gradient(135deg,var(--red),var(--orange));color:#fff;padding:26px 22px}}
.hero h1{{margin:0 0 6px;font-size:23px}}
.hero .sub{{opacity:.92;font-size:13px;line-height:1.7}}
.wrap{{max-width:1120px;margin:0 auto;padding:16px}}
.card{{background:#fff;border-radius:12px;box-shadow:0 2px 10px rgba(0,0,0,.06);margin:16px 0;overflow:hidden}}
.card h2{{margin:0;padding:13px 18px;background:var(--cream);border-left:5px solid var(--red);font-size:16px}}
.note{{padding:8px 18px;font-size:12px;color:#888}}
table{{width:100%;border-collapse:collapse;font-size:13px}}
th,td{{padding:9px 10px;text-align:left;border-bottom:1px solid #f0f0f0}}
th{{background:#fafafa;color:#666;font-weight:600}}
tr:hover{{background:#fff7ee}}
.k{{color:var(--red);font-weight:700}}
.top3{{background:#fff3e8}}
.star{{color:var(--orange)}}
.tag{{display:inline-block;background:var(--cream);color:var(--red);border:1px solid #ffd9c2;border-radius:4px;padding:1px 6px;margin:1px;font-size:11px}}
.foot{{padding:16px 18px;font-size:12px;color:#999;line-height:1.8;border-top:1px solid #eee}}
</style></head><body>
<div class="hero"><h1>{REPORT_TITLE}</h1>
<div class="sub">生成日期：{date_str}（北京时间）<br>
筛选范围：仅取<b>当日试盘</b>（probe_date == 今日），问财单句预筛 + 自研逐日复核，放量/收阳/均线/非涨停绑在同一根K线。<br>
试盘线定义：放量（量比&gt;3 或 量&gt;前5日均量2倍）+ 收阳 + 站上21日线 + 非涨停。</div></div>
<div class="wrap">
<div class="card"><h2>当日试盘 — 问财单句 + 收窄 + 自研复核，{l2_count} 只</h2>{top}</div>
<div class="foot">数据来源：问财 i 问财 API（初筛）＋ westock 日K（逐日复核）。本系统仅作量价形态教学辅助，不构成投资建议。<br>{fail_note}</div>
</div></body></html>"""


def build_markdown(date_str, l2, failed, l2_count):
    def block(title, rows):
        lines = [f"## {title}", "",
                 "| # | 代码 | 名称 | 试盘日 | 量比 | 量/前5均 | 涨跌幅 | 收盘/21线 | 起爆成本线 | 核心概念 |",
                 "|---|---|---|---|---|---|---|---|---|---|"]
        for i, r in enumerate(rows, 1):
            star = " ⭐" if i <= TOP_N else ""
            lines.append(f"| {i}{star} | {r['code']} | {r['name']} | {r['probe_date']} | "
                         f"{r['vol_ratio']}× | {r['vol_avg5']}× | {r['chg']:.2f}% | {r['close']}/{r['ma21']} | {r.get('cost_price')} | {r['concept']} |")
        if not rows:
            lines.append("（本档本次无命中）")
        return "\n".join(lines)
    md = (f"# {REPORT_TITLE} · {date_str}\n\n"
          f"- 生成日期：{date_str}\n- 当日试盘：{l2_count} 只（问财单句 + 收窄预筛，自研逐日复核）\n"
          f"- 拉取失败：{len(failed)} 只\n\n")
    md += block("当日试盘", l2) + "\n\n"
    md += "---\n*数据来源：问财 i 问财 API ＋ westock 日K 逐日复核。教学辅助，不构成投资建议。*\n"
    return md
