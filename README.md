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

* **联动图表**：1–5 月截稿分布柱状图 + 10 大专业领域分布条形图，点击即可联动筛选。
* **三视图切换**：时间轴卡片视图、2027 年 1–5 月历热力视图、可排序数据表格视图。
* **实用工具**：支持关键词搜索、CCF 等级/确认度/月份/领域/收藏筛选、自动换算北京时间（UTC+8）、一键导出 CSV 与 `.ics` 日历提醒，以及浅色/深色主题切换。

## 本地运行与手动同步

```bash
# 本地预览：直接用浏览器打开 index.html 即可

# 如需本地手动同步 ccfddl
pip install pyyaml
git clone --depth 1 https://github.com/ccfddl/ccf-deadlines.git /tmp/ccf-deadlines
python3 scripts/sync_ccfddl.py --repo-root . --ccfddl-dir /tmp/ccf-deadlines
```
