# 2027 年 1–5 月 CCF A/B 类会议截稿可视化看板

🌐 **在线访问（GitHub Pages）**：https://mysinkhub.github.io/ccf-2027-deadlines/

基于 **CCF 第七版（2026 年 3 月 31 日正式版，4 月 9 日勘误更新）** 推荐国际学术会议目录，融合 [`ccfddl/ccf-deadlines`](https://github.com/ccfddl/ccf-deadlines) 与 2027 官网 CFP 核验的 1–5 月 CCF A/B 类会议截稿交互式看板。

## 自动同步机制

本项目通过 GitHub Actions 工作流 [`.github/workflows/sync-and-deploy.yml`](.github/workflows/sync-and-deploy.yml) 每天定时自动更新：

* **执行频率**：每天 **北京时间 08:15（UTC 00:15）** 自动运行一次，也支持在 Actions 页面点击 **Run workflow** 手动触发。
* **同步逻辑**（[`scripts/sync_ccfddl.py`](scripts/sync_ccfddl.py)）：
  1. 拉取最新的 `ccfddl/ccf-deadlines` 仓库并与权威目录 [`data/ccf_2026_ab.json`](data/ccf_2026_ab.json) 精确匹配；
  2. 一旦上游 `ccfddl` 新增或更新了某会议的 2027 年 1–5 月正式截稿日，将自动覆盖往年参考记录并切换为 **「2027 已确认」**；
  3. 自动生成 [`data/ccf_ab_jan_may_2027.json`](data/ccf_ab_jan_may_2027.json) 与 [`data/deadlines.js`](data/deadlines.js)，提交回 `main` 分支并自动重新部署 GitHub Pages。

## 功能特性

* **顶栏四页独立切换**：吸顶主导航分离 **数据概览**（KPI + 统计图表 + 投稿限制速览）、**时间轴视图**、**1–5 月历视图**、**完整表格**（支持 URL 哈希路由）。
* **会议实质性投稿要求弹出卡片**（[`data/policies.json`](data/policies.json) / [`data/policies.js`](data/policies.js)）：覆盖全部 118 个会议的 6 大非页数硬性限制——**审稿人资格与新手豁免**、**投稿篇数上限**、**担保人/准入资格**（含 ARR 论文担保背书人、OpenReview 机构审核与 ORCID）、**盲审、预印本与重投冷静期**、**参会注册与费用要求**（线下/远程与投稿费/APC）、**生成式 AI、开源制品与伦理**，均附官方 CFP 年份与直链。
* **多维筛选与实用工具**：支持关键词搜索、CCF 等级/确认度/月份/领域/投稿限制（限投篇数、强制审稿、需担保人、单盲/非双盲）/收藏筛选、自动换算北京时间（UTC+8）、一键导出含投稿限制列的 CSV 与 `.ics` 日历提醒，以及浅色/深色主题切换。

## 本地运行与手动同步

```bash
# 本地预览：直接用浏览器打开 index.html 即可

# 如需本地手动同步 ccfddl
pip install pyyaml
git clone --depth 1 https://github.com/ccfddl/ccf-deadlines.git /tmp/ccf-deadlines
python3 scripts/sync_ccfddl.py --repo-root . --ccfddl-dir /tmp/ccf-deadlines
```
