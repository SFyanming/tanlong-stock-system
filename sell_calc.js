/* sell_calc.js · sell-engine 的 stdin/stdout 包装器
 * 输入(stdin JSON)：{ "rows":[{date,open,close,high,low,volume}...升序], "idx":{"YYYY-MM-DD":收盘}|null }
 * 输出(stdout JSON)：sellCalc 结果 + grade 四档评级；数据不足输出 {pend:true}
 * 引擎文件 sell_engine.js 逐字原样运行，不做任何改写，保证与 track.yanming.site 口径一致 */
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');

let raw = '';
try { raw = fs.readFileSync(0, 'utf8'); } catch (e) {}
let inp = {};
try { inp = JSON.parse(raw || '{}'); } catch (e) { process.stdout.write(JSON.stringify({pend:true})); process.exit(0); }

const rows = inp.rows || [];
if (!rows.length) { process.stdout.write(JSON.stringify({pend:true})); process.exit(0); }

/* 转成引擎要求的 bars 行格式：[日期, 开, 收, 高, 低, 量, ...] */
const bars = rows.map(function(r){
  return [String(r.date), Number(r.open), Number(r.close), Number(r.high), Number(r.low), Number(r.volume)];
});

/* 大盘映射（可选） */
let idxBars = null;
if (inp.idx && typeof inp.idx === 'object' && Object.keys(inp.idx).length) idxBars = inp.idx;

/* 在干净上下文里原样运行引擎（顶层 function/var 自动挂到 ctx 上） */
const ctx = { console: console, JSON: JSON, Math: Math, Infinity: Infinity, NaN: NaN,
  isFinite: isFinite, isNaN: isNaN, parseFloat: parseFloat, parseInt: parseInt,
  Array: Array, Object: Object, String: String, Number: Number, Boolean: Boolean,
  Date: Date, RegExp: RegExp, Error: Error, TypeError: TypeError };
vm.createContext(ctx);
try {
  vm.runInContext(fs.readFileSync(path.join(__dirname, 'sell_engine.js'), 'utf8'), ctx, { filename: 'sell_engine.js' });
} catch (e) {
  process.stdout.write(JSON.stringify({pend:true, err:String(e)})); process.exit(0);
}

let out = null;
try { out = ctx.sellCalc(bars, idxBars); } catch (e) { out = null; }
if (!out) { process.stdout.write(JSON.stringify({pend:true})); process.exit(0); }
try { out.grade = ctx.sellGradeOf(out.n); } catch (e) { out.grade = null; }
process.stdout.write(JSON.stringify(out));
