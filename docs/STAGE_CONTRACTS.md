# 阶段契约细则

本文逐阶段列出：输入、交付物、机器检查、常见失败与门禁评审要点。
契约实现位于 `src/mathmodel_agent/contracts.py`，修改契约时必须同步本文与测试。

图例：**E** = error（阻塞），**W** = warn（提醒但不阻塞）。

---

## 1. 赛题分析 `analyze`

**目标**：把题面变成可检验的问题清单，而不是一段复述。

| 项 | 内容 |
|---|---|
| 输入 | `problem.md` |
| 交付物 | `analysis/PROBLEM_ANALYSIS.md`、`analysis/FIGURE_MANIFEST.md` |
| 参考 Skill | `skills/comp-prob-analysis/SKILL.md` |

### 检查

| 级别 | 检查 | 说明 |
|---|---|---|
| E | 报告存在 | 路径正确、非空 |
| E | ≥1000 字 | 去掉空白后的字符数 |
| E | 含赛题概述 | 「赛题概述」或「问题重述」 |
| E | 含子问题拆解 | 「子问题拆解」「子问题」「问题拆解」 |
| E | 含变量/符号 | 「变量定义」「符号说明」「符号表」 |
| E | 含建模思路 | 「建模思路」「模型路线」「求解思路」 |
| E | FIGURE_MANIFEST 存在 | 独立文件或报告内区块 |
| E | ≥3 张图规划 | 识别 `fig_*` / `tikz_*` 名称 |

### 常见失败

- 只复述题目，没有拆出「输入/输出/约束/验收」；
- 图表清单只写「若干图」，没有可对账的名字；
- 遗漏题面中的单位、范围或隐藏约束。

### 门禁评审要点

1. 每个子问题是否能独立回答？
2. 假设是否明确标出「题面给出」还是「我们补充」？
3. 图表规划是否服务于论点，而不是凑数？

---

## 2. 建模推导 `model`

**目标**：把问题变成可求解、可检验的模型。

| 项 | 内容 |
|---|---|
| 输入 | `analysis/PROBLEM_ANALYSIS.md`、`analysis/FIGURE_MANIFEST.md` |
| 交付物 | `modeling/MODELING_REPORT.md` |
| 参考 Skill | `skills/comp-modeling/SKILL.md` |

### 检查

| 级别 | 检查 | 说明 |
|---|---|---|
| E | 报告存在 | |
| E | ≥1800 字 | |
| E | 含模型假设 | 「模型假设」「基本假设」 |
| E | 含符号说明 | 「符号说明」「符号表」「变量说明」 |
| E | 含模型公式 | `\begin{equation}`、`\[`、`$$`、`\frac` 任一 |
| E | 含约束条件 | 「约束条件」「约束」「s.t.」 |
| E | 含灵敏度设计 | 「灵敏度」「敏感性」 |
| W | 含结果预期范围 | 「预期范围」「结果预期」 |

### 常见失败

- 只有文字描述，没有目标函数或递推式；
- 优化模型写了约束，但代码里是事后配平；
- 没有结果预期，无法判断结果是否荒谬。

### 门禁评审要点

1. 模型选型的理由是否充分？有没有比较备选？
2. 每条约束是否真的进入求解器？
3. 灵敏度扰动哪个参数、观察哪个指标、预期方向是什么？

---

## 3. 编程求解 `code`

**目标**：把模型变成可复现的结果。

| 项 | 内容 |
|---|---|
| 输入 | `modeling/MODELING_REPORT.md`、`problem.md` |
| 交付物 | `code/*.py`、`results/all_results.json` |
| 参考 Skill | `skills/comp-code/SKILL.md` |

### 检查

| 级别 | 检查 | 说明 |
|---|---|---|
| E | 存在 `.py` | `code/` 递归 |
| E | 无 `NotImplementedError` | 占位代码不算实现 |
| E | `results/all_results.json` 存在 | |
| E | JSON 可解析且非空 | 顶层为 dict/list |
| E | 覆盖 ≥1 个子问题 | dict 顶层键数 |
| W | 结果不早于入口脚本 | `code/main.py` 比结果新则提醒 |
| W | 声明依赖 | `code/requirements.txt` |

### 常见失败

- 结果只打印在 stdout，没有落 JSON；
- 代码能跑，但结果键与子问题对不上；
- 修改代码后没有重跑，结果过期。

### 门禁评审要点

1. 一条命令能否复现全部结果？
2. 关键约束是否在代码中可验证（断言/审计），而不是口头保证？
3. 结果是否落在建模报告的预期范围内？超出时是否有解释？

---

## 4. 图表生成 `figures`

**目标**：把结果变成可读、可印刷的证据。

| 项 | 内容 |
|---|---|
| 输入 | `results/all_results.json`、`analysis/FIGURE_MANIFEST.md` |
| 交付物 | `figures/fig_*.pdf`（或 png/svg） |
| 参考 Skill | `skills/paper-figure/SKILL.md` |

### 检查

| 级别 | 检查 | 说明 |
|---|---|---|
| E | 数据图 ≥ `min_data_figures`（默认 3） | 文件名以 `fig_`/`tikz_` 开头 |
| E | 每张 >1KB | 防止空文件 |
| E | manifest 中「数据图」全部生成 | 按 stem 对账 |
| W | 存在 FIGURE_MANIFEST | 否则只做数量检查 |
| W | 优先矢量 PDF | 印刷质量 |

### 常见失败

- 图里数字硬编码，与 `results` 不一致；
- manifest 规划了 5 张，只画了 2 张；
- 有图无标题/单位/图例，正文无法引用。

### 门禁评审要点

1. 每张图是否回答一个明确问题？
2. 图中数字能否在 `results/all_results.json` 中找到？
3. 坐标轴、单位、图例、子图标签是否齐全？

---

## 5. 论文撰写 `paper`

**目标**：把证据组织成可评审的论证，并真正编译成 PDF。

| 项 | 内容 |
|---|---|
| 输入 | `modeling/MODELING_REPORT.md`、`results/all_results.json`、`figures/` |
| 交付物 | `paper/main.tex`、`paper/main.pdf`、`paper/sections/*.tex` |
| 参考 Skill | `skills/comp-paper-zh/SKILL.md`、`skills/comp-compile-zh/SKILL.md` |

### 检查

| 级别 | 检查 | 说明 |
|---|---|---|
| E | `main.tex` 存在 | |
| E | 正文 ≥3000 字 | main.tex + sections |
| E | `\documentclass` | 真的是 LaTeX |
| E | 含摘要 | `\begin{abstract}` 或「摘要」 |
| E | 章节 ≥4 个 | `paper/sections/*.tex` |
| E | 无 TODO/占位 | TODO/TBD/XXX/待补充/占位符 |
| E | `main.pdf` 存在 | |
| E | PDF 可解析 | 页数 >0 |
| E | 页数 ≥4 | |
| W | 页数 ≥8 | 竞赛常见规模 |
| W | `\cite` 有文献表 | `\bibliography` 或 `thebibliography` |

### 常见失败

- 只写 `.tex`，没编译；
- 正文数字与结果文件不一致；
- 引用只有 `\cite`，没有文献表；
- 摘要最后没写，或只有空话。

### 门禁评审要点

1. 每个结论能否指向一个结果键或一张图？
2. 摘要是否包含方法、关键数字与结论？
3. 页数、匿名、格式是否符合赛项要求？

---

## 6. 海报输出 `poster`

**目标**：把论文压缩成一张可讲述的图，并保留证据边界。

| 项 | 内容 |
|---|---|
| 输入 | `paper/main.pdf`、`paper/main.tex`、`results/all_results.json` |
| 交付物 | `poster/poster.pdf`、`poster/speech.md` |
| 参考 Skill | `skills/paper-poster/SKILL.md` |

### 检查

| 级别 | 检查 | 说明 |
|---|---|---|
| E | `poster.pdf` 存在 | |
| E | PDF 可解析 | |
| E | 单页 | 页数 == 1 |
| E | 竖版 | 高 > 宽 |
| E | 高宽比 1:√2 | 1.4142 ± 0.03 |
| E | 含团队成员姓名 | 仅在 PDF 有文本层时检查 |
| W | 短边 ≥420mm | A2 及以上 |
| W | 含关键结果数字 | 百分比或 4 位以上数字 |
| W | 提供 `speech.md` | 60–120 秒讲稿 |

### 常见失败

- 海报是多页 PDF；
- 比例是 16:9 或 A4，不是 A 系列；
- 没有团队姓名/学号；
- 只有口号，没有关键数字；
- 把启发式估值写成实验结论。

### 门禁评审要点

1. 3 秒内能否看懂「问题—方法—结果」？
2. 每个数字是否有来源与边界说明？
3. 印刷尺寸与字体是否足够大？

---

## 附：契约的开发规范

1. **只读**：契约不得写文件、不得改状态；
2. **确定性**：不依赖当前时间、随机数或网络；
3. **可解释**：失败项必须给出当前值与期望值；
4. **分级**：能阻塞的才用 `error`，风格建议用 `warn`；
5. **可测试**：新增契约必须同时有通过样例与失败样例；
6. **同步文档**：修改检查项时更新本文与 README 的表格。
