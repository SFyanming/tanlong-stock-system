# 私募探龙一号筛选系统

把「三倍量试盘 / 倍量过前五」的量价形态筛选，做成**可复用、可定时、可部署**的系统，并配套一套带「加入自选 / 云端自选池 / 探龙监测」的交互前端。

> ⚠️ **风险提示**：本系统所有内容为 AI 对公开数据的整理，仅供量价形态教学辅助，**不构成任何投资建议**。股市有风险，投资决策请自行判断，或咨询持牌证券投资咨询机构。

---

## 一、它解决什么问题

在 A 股里识别「主力试盘」留下的量价脚印，并跟踪其后的「起爆买点」：

- **试盘**：某日成交量突然放大（≥昨日 3 倍 **或** ≥前 5 日均量 2 倍），收阳、未涨停、站上 21 日线。
- **探龙一号买点**：试盘日收盘价画出「起爆成本线」，后续任意交易日收盘**放量站稳**该线，即触发买点信号（起爆量 ≥ 0.6 × 试盘量）。

## 二、两套逻辑（互斥分桶）

- **Logic 2 · 当日试盘**：`probe_date == 今日`。问财单句直出，当日收盘前即可用。
- **Logic 1 · 近 10 日试盘·非今日**：`probe_date ∈ [T-9, T-1]`。问财单句筛不准，采用**三层漏斗**：
  1. 问财初筛 `近10日量比>2` + 收窄条件，得到候选池；
  2. 逐只拉日 K，本地引擎复核「放量 + 收阳 + 站上 21 线 + 非涨停」是否**绑在同一根 K 线**；
  3. 仅保留窗口内最近一次试盘。

> Logic 2 是 Logic 1 的子集，用 `probe_date != TODAY` 显式拆成互斥两桶，当日命中优先归 Logic 2。

## 三、目录结构

```
.
├── config.py            # 策略参数中心（阈值都在这里改，勿动引擎）
├── engine.py            # 量价形态判定引擎（本地复核）
├── tanlong.py           # 探龙一号起爆买点逻辑
├── iwencai_client.py    # 问财 API 客户端（Bearer Token，key 走环境变量）
├── kline_fetcher.py     # westock 日K拉取 + 按「代码+日期」磁盘缓存
├── report.py            # 报告生成（HTML / MD / JSON）
├── main.py              # 命令行入口：跑一次完整筛选
├── run.sh               # 定时任务入口
├── sell_calc.js / sell_engine.js   # 卖出/止盈止损计算（前端）
├── test_smoke.py        # 冒烟测试
├── web/                 # 静态报告页构建
│   ├── build.py
│   └── index.html
└── server/              # 交互服务端（标准库 HTTP Server）
    ├── app.py           # HTTP 路由：搜索 / 自选池 / 探龙监测
    ├── pipeline.py      # 服务端筛选流水线 + 按 uid 隔离的自选池
    ├── cron_warm.py     # 每交易日多窗口数据预热
    ├── index.html       # 前端页面（含风险提示、uid 隔离）
    ├── DEPLOY.md        # 服务器部署说明
    └── deploy_tencent.sh / push_to_server.sh / run.sh / shipan_guard.sh
```

## 四、快速开始

```bash
cd tanlong-stock-system

# 1) 配置问财 Key（二选一，绝不写进代码/仓库）
export IWENCAI_API_KEY='sk-你的key'
# 或： echo 'sk-你的key' > ~/.workbuddy/iwencai_key

# 2) 确保本机有 westock 行情工具
#    默认路径 ~/.local/bin/westock，可用 WESTOCK_DIR 环境变量覆盖

# 3) 跑一次筛选
python3 main.py          # 或 ./run.sh

# 4) 查看结果
#    output/shipan_YYYY-MM-DD.html （主交付，红橙配色 + ⭐TOP3）
#    output/shipan_YYYY-MM-DD.md / .json
```

- 周末 / 非交易日自动跳过，无输出。
- 所有阈值集中在 `config.py`：`MA_PERIOD / PROBE_WINDOW / VOL_RATIO_PREV / VOL_AVG5_MULT / NON_LIMIT_PCT`。

## 五、交互服务端（可选）

`server/` 是一套独立的后端 + 前端，提供「搜索个股 / 加入自选 / 探龙监测」：

- 自选池按 `uid` 在服务端隔离存储（`watch_<uid>.json`），学员之间互不可见。
- K 线按「代码 + 日期」磁盘缓存（`cache/kline_window/`），同一只票当天只拉一次，14 天过期清理。
- 纯标准库实现，零 pip 依赖；默认端口 8900。

```bash
cd server
SHIPAN_PORT=8900 WESTOCK_DIR=~/.local/bin python3 app.py
# 浏览器打开 http://127.0.0.1:8900/
```

生产部署（腾讯云轻量服务器 + systemd 托管 + nginx 反代）见 [`server/DEPLOY.md`](server/DEPLOY.md)。

## 六、设计要点（踩坑固化，勿违反）

1. **粗筛必须是真条件的超集**：池子用 `量比>2`（≤ 引擎 2 倍阈值）完整覆盖「2 倍 5 均」支。调回 `>3` 会永久漏掉 2~3 倍量区间的信号。
2. **两桶互斥 + 起爆正交**：加「起爆点」时做成附加标记列，不能做第三桶，否则「当日既试盘又起爆」信息会丢。
3. **口径一致性**：判定都在本地引擎，量能条件全用比值（免疫手/股单位差），K 线统一 qfq 前复权。
4. **收窄条件是策略性排除**：`config.py` 的市值/换手/60 线/20 日涨幅在问财级预筛生效，关掉任一项改回 `None` 即放宽。

## 七、安全说明

- **密钥永不入库**：问财 Key 只走环境变量 `IWENCAI_API_KEY` 或 `~/.workbuddy/iwencai_key`。
- **学员数据不入库**：自选池 `watch_*.json`、`watchlist.json` 已加入 `.gitignore`。
- **公网 IP 已打码**：部署脚本中的服务器地址用 `SHIPAN_HOST` 环境变量传入。
- 若你 fork 后要部署到自己的服务器，按 `server/DEPLOY.md` 配置即可。

## 八、License

仅供学习交流，请勿用于商业投资建议。
