# 示例：波动电价下的微网源荷储滚动调度

这是一个**完整走完六段流水线**的教学示例，用于演示 Agent 的交付物形态，
而不是一篇获奖论文。

## 快速运行

```bash
cd examples/microgrid-rolling

# 仅用标准库，重新生成数据、结果与 SVG 图
python code/main.py

# 可选：把 SVG 转成论文用 PDF（需要 pymupdf）
python code/svg2pdf.py

# 从项目根目录运行六段验收
cd ../..
mathmodel status examples/microgrid-rolling
mathmodel validate examples/microgrid-rolling --stage paper
mathmodel report examples/microgrid-rolling
```

## 目录

| 路径 | 内容 |
|---|---|
| `problem.md` | 赛题原文（4 个问题） |
| `analysis/` | 赛题分析报告 + 图表清单 |
| `modeling/` | 建模报告（假设、符号、公式、灵敏度） |
| `code/main.py` | 确定性求解与 SVG 绘图，仅标准库 |
| `data/hourly.csv` | 168 小时演示数据（确定性生成） |
| `results/all_results.json` | 结构化结果，图/表/正文的唯一事实源 |
| `figures/` | 3 张数据图（SVG + PDF） |
| `paper/` | 中文 LaTeX 论文与 12 页 PDF |
| `poster/` | A0 竖版海报（课程作业原件）与讲解稿 |
| `.mathmodel/` | 已完成的运行状态与事件流 |

## 主要结果

| 指标 | 日前固定 | 日内滚动 | 变化 |
|---|---:|---:|---:|
| 一周总成本 | 5182.46 万元 | 4716.88 万元 | −465.59 万元（−8.98%） |
| 应急购电量 | 7537.7 kWh | 2638.2 kWh | −65.0% |
| 平均购电价 | 375.34 元/MWh | 341.62 元/MWh | −33.72 |

敏感性：更新预报误差 0% → 30% 时，节省率 13.68% → 0.11%。

## 真实性说明

- `data/hourly.csv` 是确定性生成的**教学数据**，不是真实园区数据；
- 模型是简化版，不含储能调度、随机规划与网络约束；
- 论文与海报中的结论都标注了证据边界；
- 课程作业海报（`poster/poster.pdf`）是团队真实提交的原件，其论文案例数字
  （1513.9 万元 → 1458.0 万元，−3.69%）来自另一份附件论文，不要与本示例的
  8.98% 混淆。

## 为什么示例能通过契约

- 分析报告 ≥1000 字、含四个必需章节、规划 3 张图；
- 建模报告含假设/符号/公式/约束/灵敏度；
- 代码可运行，结果 JSON 非空且覆盖 4 个问题；
- 3 张数据图与 manifest 对账一致；
- 论文 12 页、8 个章节、无 TODO、有文献表；
- 海报单页、1:1.4137、含团队姓名与关键数字。
