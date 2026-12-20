# 私募探龙一号筛选系统 · 部署说明

交互式版本（隐藏默认 Key + 搜索键 + 盘后 15:00 缓存），零依赖（仅 Python 标准库，无需 pip/Flask）。

## 一、本地预览（演示模式，不联网）

```bash
cd shipan-system/server
SHIPAN_MOCK=1 SHIPAN_PORT=8080 bash run.sh
# 浏览器打开 http://127.0.0.1:8080  →  点击「实时搜索」
```
`MOCK=1` 走本地样例 `output/shipan_2026-10-15.json`，用于验证界面与缓存口径，不发问财请求、不调 westock。

## 二、部署到腾讯云轻量服务器（ubuntu 非 root，真实数据）

服务器需具备：
- Python 3（系统自带即可，`python3 --version` ≥ 3.6）
- `~/.local/bin/westock` 行情终端（你已在龙腾系统里装好）
- i 问财 Key（服务端持有，不在前端暴露）

**一键部署：**
```bash
# 把 shipan-system/server/ 整个目录上传到服务器后，在服务器上执行：
bash deploy_tencent.sh
```
脚本会自动：① 拷贝代码 ② 校验 Python ③ 检查 Key ④ 写入 crontab（每交易日 15:30 预热缓存）⑤ 后台常驻启动 ⑥ 自检。

**Key 配置（二选一，服务端）：**
```bash
# 方式 A：环境变量（写入 ~/.bashrc）
export IWENCAI_API_KEY='sk-你的key'

# 方式 B：文件
mkdir -p ~/.workbuddy && echo 'sk-你的key' > ~/.workbuddy/iwencai_key
```

**可选：nginx 反代到域名（如 shipan.yanming.site）**
```nginx
server {
    listen 80;
    server_name shipan.yanming.site;
    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

## 三、盘后缓存规则（已内置）

- 数据于每个交易日 **15:00 收盘后** 才完整，`cron_warm.py` 在 **15:30** 自动生成当日缓存 `cache/<YYYY-MM-DD>.json`。
- 学员点击搜索时，展示的是「最近一个已收盘交易日 15:00 后」的缓存：
  - 10/15 14:00 搜索 → 展示 10/14 15:00 后的数据
  - 10/15 16:00 搜索 → 展示 10/15 15:00 后的数据
  - 周末/节假日自动回退到最近一个交易日（周五）
- 若当日缓存尚未生成（如 cron 未覆盖或刚部署），首次搜索会**实时计算**并落盘缓存，约 10–40 秒。

## 四、文件清单

| 文件 | 作用 |
|---|---|
| `app.py` | 零依赖 HTTP 服务（GET / 页面，POST /api/search 实时筛选） |
| `pipeline.py` | 编排：问财初筛→收窄→westock 复核→盘后缓存逻辑 |
| `cron_warm.py` | 每日 15:30 预热缓存（幂等） |
| `index.html` | 交互页面：隐藏默认 Key + 搜索键 + A/B 徽章 + 缓存口径条 |
| `run.sh` | 启动脚本 |
| `deploy_tencent.sh` | 服务器一键部署 |
| `cache/` | 每日盘后缓存（自动生成） |
