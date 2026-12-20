/* =====================================================================
 * 卖出判断逻辑（离场侧六信号）· 独立提取版
 * 提取自：track.yanming.site 趋势主升动态监测系统 gen_page.py
 * 日期：2026-10-19
 * ---------------------------------------------------------------------
 * 数据契约（input bars）：
 *   bars = 前复权日K数组，每根格式 [日期, 开盘, 收盘, 最高, 最低, 成交量, ...]
 *          （即腾讯 ifzq.gtimg.cn qfqday 的原始行格式）
 *   idxBars = 大盘指数（如上证 sh000001）日收盘 { 'YYYY-MM-DD': 收盘价 } 映射，
 *          可选。提供则算 ③主力脉动 ST 16 态；不提供则该项显示「计算中」，
 *          但会额外给出 DT 8 态（不依赖大盘），另一套系统可自行选用。
 *   建议至少 500 根：EMA 从首根递推，130 根以下一律不判（返回 null），
 *   500 根让 EMA 充分收敛（实测 180 根会漏 ② 蓝方块的临界日）。
 *
 * 返回（sellCalc）：
 *   { items:[{lv,tag,txt}...], n, org, pend, total:6 }
 *   lv: 'lit' = 卖点侧亮（满足） / 'org' = 注意 / 'off' = 未亮 / 'pend' = 数据没到
 *   n = 亮（lit）的数量，total = 6。亮得越多 → 卖点可信度越高。
 *   6/6 卖点确认 · 5/6 接近确认 · 4/6 过半观察 · ≤3 卖点不足（持股状态尚可）
 * 原则：只用前复权日K现算，数据没到只说计算中，绝不画假灯。
 * ===================================================================== */

/* ---------- 通达信语义基础函数（与原系统逐字一致） ---------- */
function REF(a, p){ return a.slice(0, a.length - p); }            /* 平移，长度少 p */
function MA(a, p){ var o=[],i,j,s; for(i=0;i<a.length;i++){ if(i<p-1){o.push(null);continue;} s=0; for(j=i-p+1;j<=i;j++)s+=a[j]; o.push(s/p);} return o; }
function EMA(a, p){ var kk=2/(p+1),o=[],e=null,i; for(i=0;i<a.length;i++){ e=(e==null)?a[i]:a[i]*kk+e*(1-kk); o.push(e);} return o; }
function HHV(a, p){ var o=[],i,j,m; for(i=0;i<a.length;i++){ m=-Infinity; for(j=Math.max(0,i-p+1);j<=i;j++) if(a[j]>m)m=a[j]; o.push(m);} return o; }
function LLV(a, p){ var o=[],i,j,m; for(i=0;i<a.length;i++){ m=Infinity; for(j=Math.max(0,i-p+1);j<=i;j++) if(a[j]<m)m=a[j]; o.push(m);} return o; }
function COUNT(x, p){ var o=[],i,j,c; for(i=0;i<x.length;i++){ c=0; for(j=Math.max(0,i-p+1);j<=i;j++) if(x[j])c++; o.push(c);} return o; }
function AMAF(x, a){ /* AMA(Y,a): Y=a*X+(1-a)*昨日Y，从首根链式递推 */
  var o=[], y=null, q; for(q=0;q<x.length;q++){ y=(y==null)?x[q]:a*x[q]+(1-a)*y; o.push(y); } return o; }

/* ③主力脉动 16 态原文（逐字对应源码） */
var STS16 = ['量能理想·明显走强，中线参与','走势趋强但量能不足，短线看','量价良好但没明显走强，短线看','形态尚可量能不足，轻仓看','形态变坏，重仓减大半','随大盘下跌，考虑减持','放量下跌，明显偏弱，离场观望','缩量下跌，偏弱，离场观望','形态良好强势明显，继续持有','上行趋势不变，量能转弱注意风险','仍有上涨潜力但股性偏弱，可考虑减仓','走势趋弱量能不足，减大部分','形态不佳，暂不适合参与','趋势不明偏弱，不宜参与','有走强迹象但量能不足','走势太弱，没有参与价值'];

/* ---------- 六套源码的离场侧计算（对日K逐条现算） ----------
 * bars: 前复权日K；idxBars: 大盘日收盘映射（可选）
 * 返回 sig 对象；数据不足/异常返回 null（调用方显示「计算中」） */
function tdxSellSig(bars, idxBars){
  var O=[],C=[],H=[],L=[],V=[],DT=[];
  for(var k=0;k<bars.length;k++){
    O.push(parseFloat(bars[k][1])); C.push(parseFloat(bars[k][2]));
    H.push(parseFloat(bars[k][3])); L.push(parseFloat(bars[k][4]));
    V.push(parseFloat(bars[k][5])); DT.push(String(bars[k][0]).slice(0,10));
  }
  var n = C.length;
  if(n < 130 || C.some(function(v){ return !isFinite(v); })) return null;
  var i = n - 1;

  /* ---- ⑤ 强龙标准操盘：持股/弃股 = EMA((C+H+L)/3, 10) 升降 ----
     持股态（能量线向上）= 多头状态还在 → 卖点侧未亮；
     弃股态（走降）= 卖点侧亮。 */
  var JJ = C.map(function(c,k){ return (c + H[k] + L[k]) / 3; });
  var qlA = EMA(JJ, 10);
  var ql_hold = qlA[i] > qlA[i-1];

  /* ---- ⑩ 监测器：阴阳状态机 ----
     连两日跌（C[i]<C[i-1] 且 C[i]<C[i-2]）在前一日红色持股态上 → 「主力出货」迹象，卖点侧亮；
     状态机：连两日涨→红；连两日跌→青；否则沿用前值。 */
  var red=[], cy=[], k;
  for(k=0;k<n;k++){
    var v1 = k>=2 && C[k]>C[k-1] && C[k]>C[k-2];
    var vd = k>=2 && C[k]<C[k-1] && C[k]<C[k-2];
    if(v1){ red[k]=true;  cy[k]=false; }
    else if(vd){ red[k]=false; cy[k]=true; }
    else { red[k]=k>0?red[k-1]:false; cy[k]=k>0?cy[k-1]:true; }
  }
  var jc_red  = red[i];
  var jc_buy  = cy[i-1] && (C[i]>C[i-1] && C[i]>C[i-2]);   /* 主力吸筹（买侧事件，仅作文字） */
  var jc_sell = red[i-1] && (C[i]<C[i-1] && C[i]<C[i-2]);  /* 主力出货 → 卖点侧亮 */

  /* ---- ⑧ 短期趋势评定：MACD(12,26,9) 四态 ----
     近5根红柱≥3 且 柱体走降 → 「多头转弱，逢高减仓」(state=2) 亮；
     近5根绿柱≥3 且 柱体继续走低 → 「空头势强，清仓离场」(state=3) 亮；
     state=1 多头势强 = 多头状态还在（未亮）；state=4 空头转弱 = 注意；
     state=0 趋势不明 = 注意。 */
  var e12=EMA(C,12), e26=EMA(C,26);
  var dif=C.map(function(v,kk){ return e12[kk]-e26[kk]; });
  var dea=EMA(dif,9), macd=dif.map(function(v,kk){ return (v-dea[kk])*2; });
  var c5up=COUNT(macd.map(function(v){ return v>0; }),5)[i];
  var c5dn=COUNT(macd.map(function(v){ return v<0; }),5)[i];
  var qs_state, qs_txt;
  if(c5up>=3 && macd[i]>=macd[i-1]){ qs_state=1; qs_txt='多头势强，持股待涨'; }
  else if(c5up>=3){ qs_state=2; qs_txt='多头转弱，逢高减仓'; }
  else if(c5dn>=3 && macd[i]<macd[i-1]){ qs_state=3; qs_txt='空头势强，清仓离场'; }
  else if(c5dn>=3){ qs_state=4; qs_txt='空头转弱，择机入场'; }
  else { qs_state=0; qs_txt='趋势不明，持币观望'; }
  var mv60=MA(V,60);
  var ztRef = Math.round(C[i-2]*1.1*100)/100;   /* 涨停价近似：昨收×1.1 四舍五入到分 */
  var qs_attack = macd[i]>=macd[i-1] && V[i]>=mv60[i] && C[i]>=C[i-1]*1.0382 && C[i-1]!==ztRef;

  /* ---- ④ 主力脉动主图：AMA 自适应均线红/青带 ----
     AMAP=(3C+O+H+L)/6；AMA0=AMA(AMAP,1/3)；AMA1=AMA(AMA0,1/9)。
     AMAP>AMA1 且 AMA0>AMA1 = 红带（多头，未亮）；两者皆反 = 青带（空头，亮）；
     一多一空 = 红青转换（注意）。 */
  var AMAPa=C.map(function(c,kk){ return (3*c + O[kk] + H[kk] + L[kk]) / 6; });
  var AMA0a=AMAF(AMAPa, 1/3), AMA1a=AMAF(AMA0a, 1/9), AMA3a=AMAF(AMA0a, 1/60);
  var mlb1 = AMAPa[i] > AMA1a[i], mlb01 = AMA0a[i] > AMA1a[i];
  var mlBand = (mlb1 && mlb01) ? 'red' : ((!mlb1 && !mlb01) ? 'cyan' : 'mid');

  /* ---- ② 筹码决策副图·蓝方块：A16=EMA(34日随机值,8) vs A17=EMA(A16,5) ----
     A16>A17 = 天蓝方块看多（未亮）；A16<=A17 = 绿方块偏空（注意）。 */
  var A3k=C.map(function(c,kk){ return (2*c + H[kk] + L[kk]) / 4; });
  var A4k=LLV(L,34), A5k=HHV(H,34);
  var rawst=A3k.map(function(v,kk){ return A5k[kk]>A4k[kk] ? 100*(v-A4k[kk])/(A5k[kk]-A4k[kk]) : 50; });
  var A16=EMA(rawst,8), A17=EMA(A16,5);
  var cm_blue = A16[i] > A17[i];

  /* ---- ③ 主力脉动副图：YYAVX 六分项 → ST 16 态 / DT 8 态 ----
     YYAVX = 六个 ±10 分项之和（C/MA5/MA10/MA20 排列 + MA20 走向），
     CROSS(YYAVX,1) 上穿 / 下穿 × 量增(量MA5>=量MA10) × 强于大盘(C/INDEXC >= MA5(C/INDEXC))
     组成 16 态。防守态（5,6,7,8,11,12,14,16：形态变坏/随大盘跌/放量跌/缩量跌/偏弱类）= 卖点侧亮；
     进攻态（1,2,3,4,9,10）= 多头状态还在（未亮）。ST 态需要大盘指数；没有大盘时 DT 8 态兜底。 */
  var ma5s=MA(C,5), ma10s=MA(C,10), ma20s=MA(C,20), mv5s=MA(V,5), mv10s=MA(V,10);
  function ylvx(kk){
    if(kk<21 || ma20s[kk]==null || ma20s[kk-1]==null || ma5s[kk]==null) return null;
    return (C[kk]>ma5s[kk]?10:-10)+(ma5s[kk]>ma10s[kk]?10:-10)+(C[kk]>ma10s[kk]?10:-10)
          +(ma5s[kk]>ma20s[kk]?10:-10)+(C[kk]>ma20s[kk]?10:-10)+(ma20s[kk]>ma20s[kk-1]?10:-10);
  }
  var yv3=ylvx(i), yvp3=ylvx(i-1), mp=null;
  if(yv3!=null && yvp3!=null && mv5s[i]!=null && mv10s[i]!=null){
    var jx3 = yvp3<=1 && yv3>1, sx3 = yvp3>=1 && yv3<1;
    var up3 = yv3>=1 && yvp3>=1, dn3 = yv3<1 && yvp3<1;
    var zl3 = mv5s[i] >= mv10s[i];                 /* 量增 */
    var qy3 = null;                                /* 强于大盘（需指数） */
    if(idxBars){
      var ica=[], lastIc=null, kq, firstIc=null;
      for(kq=0;kq<n;kq++){ var iv=idxBars[DT[kq]]; if(iv!=null){ lastIc=iv; ica.push(iv); } else if(lastIc!=null) ica.push(lastIc); else ica.push(null); }
      for(kq=0;kq<n;kq++){ if(ica[kq]!=null){ firstIc=ica[kq]; break; } }
      if(firstIc!=null){
        for(kq=0;kq<n;kq++) if(ica[kq]==null) ica[kq]=firstIc;
        var dslx=C.map(function(v,kk){ return v/ica[kk]; });
        var dslx1=MA(dslx,5);
        if(dslx1[i]!=null && dslx1[i-1]!=null) qy3 = dslx[i] >= dslx1[i];
      }
    }
    var st3=null, dt3=null;
    if(jx3)      dt3 = zl3?1:2;
    else if(sx3) dt3 = zl3?3:4;
    else if(up3) dt3 = zl3?5:6;
    else if(dn3) dt3 = zl3?7:8;
    if(qy3!=null){
      if(jx3)      st3 = zl3?(qy3?1:3):(qy3?2:4);
      else if(sx3) st3 = zl3?(qy3?5:7):(qy3?6:8);
      else if(up3) st3 = zl3?(qy3?9:11):(qy3?10:12);
      else if(dn3) st3 = zl3?(qy3?13:15):(qy3?14:16);
    }
    mp = { st: st3, dt: dt3, yv: yv3 };
  }

  return {
    ql_hold: ql_hold,                       /* ⑤ true=持股态(未亮) false=弃股态(亮) */
    jc_red: jc_red, jc_buy: jc_buy, jc_sell: jc_sell,   /* ⑩ */
    qs_state: qs_state, qs_txt: qs_txt, qs_attack: qs_attack,  /* ⑧ */
    ml: { band: mlBand, fast: mlb01 },      /* ④ 'red'|'mid'|'cyan' */
    cm_blue: cm_blue,                       /* ② true=蓝方块看多(未亮) false=绿方块(注意) */
    mp: mp,                                 /* ③ {st:1-16|null, dt:1-8|null} */
    dbg: { macd: macd[i], dif: dif[i], dea: dea[i], ql_a: qlA[i] }  /* 对拍用 */
  };
}

/* ---------- 六项卖点二元判定 ----------
 * 输入：sig（tdxSellSig 的返回值）；输出：{items,n,org,pend,total}
 * 判定口径与原系统完全一致：亮得越多 → 卖点可信度越高。 */
function sellCalc(bars, idxBars){
  var s = tdxSellSig(bars, idxBars);
  if(!s) return null;
  var items = [];
  function it(lv, tag, txt){ items.push({ lv: lv, tag: tag, txt: txt }); }

  /* ⑤ 持股线 */
  it(s.ql_hold ? 'off' : 'lit', '⑤ 持股线',
    s.ql_hold ? '持股态，典型价 10 日能量线向上' : '弃股态，持股线走降');

  /* ⑩ 主力监测 */
  var t10 = s.jc_red ? '红色持股态' : '青色观望态';
  if(s.jc_buy)  t10 += '；今日现「主力吸筹」迹象';
  if(s.jc_sell) t10 += '；今日现「主力出货」迹象';
  it(s.jc_sell ? 'lit' : (s.jc_red ? 'off' : 'org'), '⑩ 主力监测', t10);

  /* ⑧ 趋势评定：state 2「逢高减仓」/ 3「清仓离场」是源码原话 = 亮 */
  var lv8 = (s.qs_state === 1) ? 'off' : ((s.qs_state === 2 || s.qs_state === 3) ? 'lit'
          : (s.qs_state === 4 ? 'org' : 'pend'));
  it(lv8, '⑧ 趋势评定', s.qs_txt + (s.qs_attack ? '；今日放量上攻' : ''));

  /* ③ 主力脉动 16 态：防守态 = 亮；ST 需大盘，没大盘走 DT 8 态防守面（dt∈{5,6,7,8}） */
  if(s.mp){
    var st = s.mp.st, lv3, txt3;
    if(st != null){
      lv3 = ([1,2,3,4,9,10].indexOf(st) >= 0) ? 'off'
          : (([5,6,7,8,11,12,14,16].indexOf(st) >= 0) ? 'lit' : 'org');
      txt3 = STS16[st-1];
    } else if(s.mp.dt != null){
      var dt = s.mp.dt;
      lv3 = (dt <= 4) ? 'off' : 'lit';
      txt3 = STS16[(dt-1)*2] + '（无大盘数据，按 8 态口径）';
    } else { lv3 = 'pend'; txt3 = '数据计算中'; }
    it(lv3, '③ 主力脉动', txt3);
  } else it('pend', '③ 主力脉动', '数据计算中');

  /* ④ 趋势带 */
  it(s.ml.band === 'red' ? 'off' : (s.ml.band === 'mid' ? 'org' : 'lit'), '④ 趋势带',
    s.ml.band === 'red' ? '红带，自适应均线多头'
    : (s.ml.band === 'mid' ? '红青转换，阵型修复中' : '青带，均线走空'));

  /* ② 蓝方块 */
  it(s.cm_blue ? 'off' : 'org', '② 蓝方块',
    s.cm_blue ? '蓝方块亮，多空力量翻多' : '绿方块，多空力量偏空观望');

  var n=0, org=0, pend=0;
  items.forEach(function(r){
    if(r.lv==='lit') n++; else if(r.lv==='org') org++; else if(r.lv==='pend') pend++;
  });
  return { items: items, n: n, org: org, pend: pend, total: 6 };
}

/* ---------- 四档评级（与原系统一致） ---------- */
function sellGradeOf(n){
  if(n >= 6) return { t: '卖点确认', c: '#c22f0a', bg: '#fdeae4',
                      d: '6 项离场信号全部亮，卖点已确认' };
  if(n === 5) return { t: '接近确认', c: '#b02558', bg: '#fbe4ee',
                       d: '还差 1 个到卖点确认线' };
  if(n === 4) return { t: '过半观察', c: '#b3662e', bg: '#fff3e4',
                       d: '过半了，卖点侧在聚集' };
  return { t: '卖点不足', c: '#1e7a46', bg: '#e6f6ec',
           d: '亮得少，持股状态尚可' };
}
