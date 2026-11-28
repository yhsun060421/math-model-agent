# 图表清单（FIGURE_MANIFEST）

## 数据图

**数据图**

- `fig_load_pv` — 一周负荷与光伏出力折线图 — 数据来源 `results/all_results.json` / `data/hourly.csv` — 用途：说明源荷时间错配
- `fig_strategy_cost` — 日前固定与日内滚动总成本柱状图 — 数据来源 `results/all_results.json:Q2_strategy_cost` — 用途：对比两种策略
- `fig_sensitivity` — 节省率随更新预报误差变化折线图 — 数据来源 `results/all_results.json:Q3_sensitivity` — 用途：给出适用边界

## 流程/架构图

**流程/架构图**

- `tikz_pipeline` — 决策流程图（可选） — 由论文写作阶段用 TikZ 绘制 — 用途：说明日前与日内的信息流

## 对账规则

- 数据图必须由 `paper-figure` 阶段生成，文件名前缀 `fig_`；
- 架构图前缀 `tikz_`，不计入数据图数量；
- 每张图必须被论文正文至少引用一次；
- 图中数字必须能追溯到 `results/all_results.json`。
