# -*- coding: utf-8 -*-
"""把引擎产出(output/shipan_*.json) 注入成自包含静态看板 web/index.html。
云端沙箱无 westock/Key，故采用「真实数据内嵌」静态站形态，部署即可看。"""
import json
import os
import glob
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.normpath(os.path.join(BASE, "..", "output"))
WEB_DIR = BASE

TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>私募探龙一号筛选系统</title>
<style>
:root{--red:#e23a0e;--orange:#ff6a00;--cream:#fff7ee;--ink:#222;--line:#f0e6dc;}
*{box-sizing:border-box;margin:0;padding:0}
body{font-family:-apple-system,"PingFang SC","Microsoft YaHei",sans-serif;background:#faf7f4;color:var(--ink);-webkit-font-smoothing:antialiased}
.hero{position:relative;overflow:hidden;color:#fff;padding:52px 20px 46px;background:radial-gradient(1100px 420px at 88% -12%,rgba(255,213,140,.38),transparent 62%),radial-gradient(900px 460px at -8% 115%,rgba(96,8,0,.5),transparent 62%),linear-gradient(135deg,#9c0f02 0%,var(--red) 46%,var(--orange) 100%)}
.hero::before{content:'';position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.07) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.07) 1px,transparent 1px);background-size:46px 46px;-webkit-mask-image:radial-gradient(ellipse at 28% 42%,#000 28%,transparent 74%);mask-image:radial-gradient(ellipse at 28% 42%,#000 28%,transparent 74%)}
.hero .kbars{position:absolute;right:5%;bottom:0;height:130px;display:flex;align-items:flex-end;gap:11px;opacity:.55;pointer-events:none}
.hero .kbars i{display:block;width:15px;border-radius:3px 3px 0 0;background:linear-gradient(180deg,rgba(255,255,255,.92),rgba(255,255,255,.22));position:relative;animation:krise 1s cubic-bezier(.2,.8,.3,1) both}
.hero .kbars i::after{content:'';position:absolute;left:50%;top:-16px;width:2px;height:calc(100% + 22px);transform:translateX(-50%);background:rgba(255,255,255,.32)}
.hero .kbars i:nth-child(1){height:36px;animation-delay:.05s}
.hero .kbars i:nth-child(2){height:62px;animation-delay:.15s}
.hero .kbars i:nth-child(3){height:48px;animation-delay:.25s}
.hero .kbars i:nth-child(4){height:86px;animation-delay:.35s}
.hero .kbars i:nth-child(5){height:66px;animation-delay:.45s}
.hero .kbars i:nth-child(6){height:104px;animation-delay:.55s}
@keyframes krise{from{transform:scaleY(.2);transform-origin:bottom;opacity:0}to{transform:scaleY(1);transform-origin:bottom;opacity:1}}
.hero .inner{position:relative;max-width:1140px;margin:0 auto}
.hero .brandpill{display:inline-flex;align-items:center;gap:9px;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.38);backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px);border-radius:999px;padding:6px 18px;font-size:12.5px;letter-spacing:3px;font-weight:600}
.hero .brandpill .dot{width:7px;height:7px;border-radius:50%;background:#ffd98a;box-shadow:0 0 12px #ffd98a;animation:hdot 2.2s ease-in-out infinite}
@keyframes hdot{0%,100%{opacity:1}50%{opacity:.3}}
.hero h1{margin-top:20px;font-size:42px;font-weight:900;letter-spacing:5px;background:linear-gradient(100deg,#ffffff 25%,#ffe4b8 45%,#fff8ec 52%,#ffffff 75%);background-size:220% 100%;-webkit-background-clip:text;background-clip:text;color:transparent;filter:drop-shadow(0 5px 16px rgba(80,10,0,.45));animation:hshine 4.5s linear infinite}
@keyframes hshine{to{background-position:-220% 0}}
.hero .slogan{margin-top:14px;display:flex;align-items:center;gap:12px;font-size:20px;font-weight:800;letter-spacing:3px;color:#ffd98a;text-shadow:0 2px 10px rgba(80,10,0,.4);animation:fadeup .9s .35s both}
.hero .slogan::before{content:'';flex:0 0 auto;width:4px;height:22px;border-radius:3px;background:linear-gradient(180deg,#ffd98a,#ff8a3d);box-shadow:0 0 10px rgba(255,180,90,.6)}
.hero .slogan em{font-style:normal;background:linear-gradient(100deg,#ffe9c2,#fff7ec,#ffe9c2);-webkit-background-clip:text;background-clip:text;color:transparent}
@keyframes fadeup{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
.hero .sub{margin-top:16px;display:inline-block;background:rgba(255,255,255,.12);border:1px solid rgba(255,255,255,.26);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);border-radius:12px;padding:11px 18px;font-size:13px;line-height:1.9;max-width:780px}
.hero .sub b{color:#ffd98a}
.wrap{max-width:1140px;margin:0 auto;padding:18px 16px 40px}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:18px 0}
.stat{background:#fff;border-radius:12px;padding:14px 16px;box-shadow:0 2px 10px rgba(0,0,0,.05);border:1px solid var(--line)}
.stat .n{font-size:26px;font-weight:800;color:var(--red);line-height:1}
.stat .l{font-size:12px;color:#888;margin-top:6px}
.def{background:var(--cream);border:1px solid #ffd9c2;border-radius:12px;padding:14px 16px;font-size:13px;line-height:1.9;color:#5a3a28;margin-bottom:8px}
.def b{color:var(--red)}
.sec{margin:26px 0 8px;display:flex;align-items:center;gap:10px}
.sec .bar{width:5px;height:22px;background:var(--red);border-radius:3px}
.sec h2{font-size:18px}
.sec .cnt{font-size:13px;color:var(--orange);font-weight:700}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(255px,1fr));gap:14px;margin-top:14px}
.card{background:#fff;border-radius:14px;padding:15px 16px;box-shadow:0 2px 10px rgba(0,0,0,.05);border:1px solid var(--line);position:relative;overflow:hidden;transition:transform .15s,box-shadow .15s}
.card:hover{transform:translateY(-3px);box-shadow:0 8px 22px rgba(226,58,14,.12)}
.card.top{background:linear-gradient(180deg,#fffaf4,#fff);border-color:#ffcaa8}
.card .rank{position:absolute;top:12px;right:14px;font-size:13px;color:#bbb;font-weight:700}
.card .star{color:var(--orange);font-size:15px;margin-left:4px}
.code{font-size:18px;font-weight:800;color:var(--red)}
.name{font-size:13px;color:#666;margin-left:8px}
.datebadge{display:inline-block;margin-top:8px;background:var(--cream);color:var(--red);border:1px solid #ffd9c2;border-radius:20px;padding:2px 10px;font-size:11px;font-weight:700}
.hit{display:inline-block;margin-top:8px;margin-left:6px;border-radius:20px;padding:2px 10px;font-size:11px;font-weight:800;vertical-align:middle}
.hit.ab{background:var(--red);color:#fff}
.hit.a{background:var(--orange);color:#fff}
.hit.b{background:var(--cream);color:var(--red);border:1px solid #ffd9c2}
.abmark{color:var(--red);font-weight:800;font-size:11px;margin-left:3px}
.big{display:flex;align-items:baseline;gap:6px;margin:12px 0 6px}
.big .v{font-size:34px;font-weight:900;color:var(--red);line-height:1}
.big .u{font-size:13px;color:#999}
.big .lab{font-size:12px;color:#999;margin-left:auto}
.row{display:flex;justify-content:space-between;font-size:12.5px;color:#555;padding:3px 0;border-bottom:1px dashed #f3ece4}
.row span:last-child{font-weight:700;color:#333}
.barwrap{height:6px;background:#f1e8df;border-radius:4px;margin-top:10px;overflow:hidden}
.barfill{height:100%;background:linear-gradient(90deg,var(--orange),var(--red));border-radius:4px}
.tags{margin-top:11px;display:flex;flex-wrap:wrap;gap:5px}
.tag{background:var(--cream);color:var(--red);border:1px solid #ffd9c2;border-radius:5px;padding:2px 7px;font-size:11px}
.empty{color:#aaa;font-size:13px;padding:20px 4px}
.foot{margin-top:34px;padding:18px;font-size:12px;color:#999;line-height:1.9;border-top:1px solid var(--line);background:#fff;border-radius:12px}
.foot b{color:#666}
@media(max-width:640px){.stats{grid-template-columns:repeat(2,1fr)}.hero h1{font-size:27px;letter-spacing:2.5px}.hero .slogan{font-size:15px;letter-spacing:1.5px}.hero .kbars{display:none}.hero{padding:38px 16px 34px}}
</style>
</head>
<body>
<div class="hero">
  <div class="kbars"><i></i><i></i><i></i><i></i><i></i><i></i></div>
  <div class="inner">
    <span class="brandpill"><span class="dot"></span>AI 监控，智能擒龙</span>
    <h1>私募探龙一号筛选系统</h1>
    <div class="slogan">试盘露锋芒，<em>探龙擒主升</em></div>
    <div class="sub" id="sub"></div>
  </div>
</div>
<div class="wrap">
  <div class="stats" id="stats"></div>
  <div class="def">
    <b>试盘线定义</b>：放量（量比&gt;3 <b>或</b> 量&gt;前5日均量2倍）＋ 收阳 ＋ 站上21日线 ＋ 非涨停。<br>
    <b>筛选范围</b>：仅取<b>当日试盘</b>（probe_date == 今日），问财单句预筛 + 自研逐日复核，放量/收阳/均线/非涨停绑在同一根K线。<br>
    <b>命中标注</b>：卡片徽章——<b>A+B 双命中</b>（量比&gt;3 且 量/5均&gt;2）· 仅量比A · 仅量/5均B；指标后 <b>A✓/B✓</b> 标记该条量能达标的分支。<br>
    <b>探龙一号</b>：试盘日收盘价=起爆成本价，画水平线为起爆成本线；后续任意一天收盘突破该线且量能达标(起爆量≥0.6×试盘量)→ 短线起爆买点。
  </div>
  <div class="sec"><div class="bar"></div><h2>当日试盘</h2><span class="cnt" id="c2"></span></div>
  <div class="grid" id="g2"></div>
  <div class="foot" id="foot"></div>
</div>
<script>
const DATA = __DATA_JSON__;
const TOP_N = 3;
function fmt(v,d){return v==null?'—':(typeof v==='number'?v.toFixed(d===undefined?2:d):v);}
function card(r,idx,top){
  const pct = Math.min(100, (r.vol_ratio/12)*100);
  const a = r.vol_ratio>3, b = r.vol_avg5>2;
  const hitTxt = (a&&b)?'A+B 双命中':(a?'仅量比A':(b?'仅量/5均B':''));
  const hitCls = (a&&b)?'ab':(a?'a':'b');
  const hit = hitTxt ? '<span class="hit '+hitCls+'">'+hitTxt+'</span>' : '';
  const star = idx<TOP_N ? '<span class="star">⭐</span>' : '';
  const tags = (!r.concept||r.concept==='-') ? '' :
    '<div class="tags">'+r.concept.split('、').slice(0,4).map(c=>'<span class="tag">'+c+'</span>').join('')+'</div>';
  return '<div class="card'+(top?' top':'')+'">'+
    '<div class="rank">#'+(idx+1)+star+'</div>'+
    '<span class="code">'+r.code+'</span><span class="name">'+r.name+'</span>'+
    '<span class="datebadge">试盘日 '+r.probe_date+'</span>'+hit+
    '<div class="big"><span class="v">'+fmt(r.vol_ratio,1)+'</span><span class="u">×</span><span class="lab">量比（越大越强）'+(a?' <span class="abmark">A✓</span>':'')+'</span></div>'+
    '<div class="barwrap"><div class="barfill" style="width:'+pct+'%"></div></div>'+
    '<div class="row"><span>量/前5均量'+(b?' <span class="abmark">B✓</span>':'')+'</span><span>'+fmt(r.vol_avg5,1)+'×</span></div>'+
    '<div class="row"><span>当日涨跌幅</span><span>'+(r.chg!=null?r.chg.toFixed(2)+'%':'—')+'</span></div>'+
    '<div class="row"><span>收盘 / 21日线</span><span>'+fmt(r.close,2)+' / '+fmt(r.ma21,2)+'</span></div>'+
    '<div class="row"><span>起爆成本线</span><span style="color:var(--red)">'+fmt(r.cost_price,2)+'</span></div>'+
    tags+'</div>';
}
function render(list,el){
  if(!list||!list.length){el.innerHTML='<div class="empty">本档本次无命中。</div>';return;}
  el.innerHTML = list.map((r,i)=>card(r,i,i<TOP_N)).join('');
}
document.getElementById('sub').innerHTML = '生成日期：<b>'+DATA.date+'</b>（北京时间）　·　候选池 '+DATA.pool_count+' 只，经 westock 日K 自研逐日复核后呈现。';
document.getElementById('stats').innerHTML =
  [['候选池',DATA.pool_count],['当日试盘命中',(DATA.logic2||[]).length],['拉取失败',(DATA.failed||[]).length]]
  .map(s=>'<div class="stat"><div class="n">'+s[1]+'</div><div class="l">'+s[0]+'</div></div>').join('');
document.getElementById('c2').textContent = (DATA.logic2||[]).length+' 只';
render(DATA.logic2, document.getElementById('g2'));
const fail = (DATA.failed||[]).length ? '拉取失败 '+DATA.failed.length+' 只：'+DATA.failed.join('、') : '拉取失败 0 只。';
document.getElementById('foot').innerHTML = '<b>数据来源</b>：问财 i 问财 API（初筛）＋ westock 日K（逐日复核）。<br>'+fail+'<br>本系统仅作量价形态教学辅助，<b>不构成投资建议</b>。';
</script>
</body>
</html>"""


def latest_output():
    files = sorted(glob.glob(os.path.join(OUT_DIR, "shipan_*.json")))
    return files[-1] if files else None


def build():
    f = latest_output()
    if not f:
        print("NO_OUTPUT_JSON"); sys.exit(1)
    data = json.load(open(f, encoding="utf-8"))
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = TEMPLATE.replace("__DATA_JSON__", payload)
    out = os.path.join(WEB_DIR, "index.html")
    open(out, "w", encoding="utf-8").write(html)
    print("BUILD_OK " + out)
    print("  date=%s pool=%s L2=%d failed=%d" % (
        data.get("date"), data.get("pool_count"),
        len(data.get("logic2", [])), len(data.get("failed", []))))


if __name__ == "__main__":
    build()
