# 上传到 GitHub · 操作指南

仓库已在本机整理好并本地提交，位于：

```
/Users/yuannichunguangmingmei/WorkBuddy/2026-10-15-11-46-12/tanlong-stock-system/
```

目标仓库：**https://github.com/SFyanming/tanlong-stock-system**（公开仓库）

---

## 你需要做的（只有两步）

### 第 1 步：在 GitHub 网页新建仓库

1. 打开 https://github.com/new
2. **Repository name** 填：`tanlong-stock-system`
3. Owner 选：`SFyanming`
4. 选择 **Public**（公有仓库）
5. **不要**勾选 "Add a README" / ".gitignore" / "license"（本地已备好，避免冲突）
6. 点 **Create repository**

> 如果仓库已经建好了，跳过这步。

### 第 2 步：双击脚本推送

在项目目录里找到 `push_to_github.command`，**双击**（或拖进终端回车）。

会依次提示：
1. 自动检测本地改动并提交（首次已提交，会显示"没有新改动"）
2. `请输入 GitHub Token` → 粘贴你的 Personal Access Token
3. 自动推送，显示 ✅ 成功

- Token 输入时**屏幕不显示字符是正常的**（安全设计）。
- Token 只用于本次推送，**不会保存**到本机任何文件。

---

## Token 怎么来（如果没有）

1. 打开 https://github.com/settings/tokens
2. **Generate new token → Classic**
3. Note 随便填（如 `shipan-push`），Expiration 选 **No expiration**
4. 权限只勾 **repo**（其余全不勾）
5. 生成后复制那串 `ghp_` 开头的字符（**只显示一次**，先复制好）

> 若 token 曾经在截图/对话里明文出现过，去上面的页面点 **Revoke** 后重建一个。

---

## 日常更新代码后

改完源码，重新双击 `push_to_github.command` 即可：脚本会自动 `git add + commit + push`，粘贴一次 token 完成。

⚠️ 注意：本仓库是**本地独立目录**（`tanlong-stock-system/`），不是原开发目录 `shipan-system/`。源码有更新时，需先把改动的文件同步进本仓库对应位置，再运行脚本。

---

## 推送后自检（可选）

在终端进入仓库目录执行，理想结果如下：

```bash
cd /Users/yuannichunguangmingmei/WorkBuddy/2026-10-15-11-46-12/tanlong-stock-system
grep -c 'ghp_' .git/config      # 应为 0（token 未残留）
git config branch.main.remote   # 应为 origin
```

---

## 常见问题

- **Repository not found**：确认第 1 步仓库已建好、Owner 是 `SFyanming`（用户名不是显示名）、token 属于该账号且勾了 `repo`。
- **This repository moved...**：GitHub 重定向提示，不是错误，忽略即可。
- **Invalid username or token**：token 复制不完整，或选成了细粒度 token（github_pat_）；请用 classic（ghp_）。
