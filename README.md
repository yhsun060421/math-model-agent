<div align="center">
  <img src="docs/assets/banner.svg" alt="MathModel Copilot" width="100%">
</div>

<h1 align="center">MathModel Copilot</h1>

<p align="center">
  <b>可审计的人机协同数学建模智能体</b><br>
  从赛题分析到论文与海报，六段式流水线 · 机器契约 · 人工门禁 · 全链路可追溯
</p>

<p align="center">
  <a href="https://github.com/yhsun060421/math-model-agent/actions/workflows/ci.yml"><img src="https://github.com/yhsun060421/math-model-agent/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/License-MIT-2ea44f" alt="License">
  <a href="https://github.com/yhsun060421/math-model-agent/releases"><img src="https://img.shields.io/github/v/release/yhsun060421/math-model-agent?include_prereleases&sort=semver" alt="Release"></a>
  <img src="https://img.shields.io/badge/Skills-7%2F89-5eead4" alt="Skills">
  <img src="https://img.shields.io/badge/PRs-welcome-f0a35e" alt="PRs welcome">
</p>

<p align="center">
  <a href="#quickstart">快速开始</a> ·
  <a href="#pipeline">流水线</a> ·
  <a href="#agent">能力</a> ·
  <a href="#case">案例</a> ·
  <a href="#poster">海报</a> ·
  <a href="docs/ARCHITECTURE.md">架构文档</a>
</p>

---

## 项目简介

**MathModel Copilot 是一个面向数学建模竞赛的六段式 Agent。**

它在项目目录中读取赛题、调用工具、产出交付物，并在每个阶段等待人工确认。内置 7 个
实际使用的 Skill，覆盖「赛题分析 → 建模推导 → 编程求解 → 图表生成 → 论文撰写 → 海报输出」。

| 能力 | 说明 |
|---|---|
| 阶段状态 | `.mathmodel/state.json` 记录当前阶段、尝试次数与人工裁决 |
| 工具执行 | 受限文件读写、Python 运行、LaTeX 编译 |
| 机器契约 | 每个阶段逐项验收，未通过则停留在当前阶段 |
| 人工门禁 | `mathmodel gate approve` 批准后进入下一阶段 |
| 全链路留痕 | 事件流、阶段摘要、校验结果、token 用量 |
| 离线模式 | 无 API Key 时生成阶段简报，交给任意 Agent 执行 |

> 本仓库聚焦课程作业实际使用的 7 个 Skill，来源为
> [`math-model-skills`](https://github.com/yhsun060421/math-model-skills)
> 的数学建模竞赛与论文写作目录，按完整交付链路组织为一条可执行的 Agent 流水线。

---

<a id="agent"></a>

## Agent 的作用

给定一道赛题，MathModel Copilot 在项目目录中完成以下工作：

1. **赛题分析**：读取题面与附件，拆解子问题，建立变量/符号表、数据需求与图表规划。
2. **建模推导**：为每个子问题选择模型，写出假设、目标函数、约束、求解算法与灵敏度方案。
3. **编程求解**：实现可运行代码，逐问求解，输出结构化的 `results/all_results.json`。
4. **图表生成**：从结果文件生成出版级数据图，并与图表清单对账。
5. **论文撰写**：按竞赛结构写完整中文论文，编译为 PDF，检查页数、引用与占位内容。
6. **海报输出**：提炼论文主线，生成 A 系列竖版单页海报与讲解稿。

每个阶段结束后，Agent 会运行该阶段的机器契约，列出通过项与未通过项；人审查交付物后
执行 `gate approve`，流水线才进入下一阶段。全部六段完成后，`mathmodel report` 生成
一份包含阶段状态、交付物、裁决记录与 token 用量的运行报告。

---

## 架构

```mermaid
flowchart TB
    U[人：定义问题 / 审假设 / 解释结果] --> O[Orchestrator<br/>状态机 + 门禁]
    O --> S1[1 赛题分析]
    S1 --> G1{人工确认}
    G1 -->|approve| S2[2 建模推导]
    G1 -->|revise| S1
    S2 --> G2{人工确认}
    G2 -->|approve| S3[3 编程求解]
    G2 -->|revise| S2
    S3 --> G3{人工确认}
    G3 -->|approve| S4[4 图表生成]
    G3 -->|revise| S3
    S4 --> G4{人工确认}
    G4 -->|approve| S5[5 论文撰写]
    G4 -->|revise| S4
    S5 --> G5{人工确认}
    G5 -->|approve| S6[6 海报输出]
    G5 -->|revise| S5
    S6 --> G6{人工确认}
    G6 -->|approve| D[交付：PDF + 海报 + 报告]

    K[(skills/<br/>7 个 SKILL.md)] -.按阶段加载.-> O
    O --> T[工具层<br/>read/write/run_python/compile_latex]
    T --> A[(项目产物<br/>analysis/ modeling/ code/<br/>results/ figures/ paper/ poster/)]
    O --> ST[(.mathmodel<br/>state / events / transcripts)]
```

**分层职责**

| 层 | 位置 | 作用 |
|---|---|---|
| 知识层 | `skills/` | 7 份 Skill 手册，作为阶段提示词的参考 |
| 编排层 | `src/mathmodel_agent/orchestrator.py` | 阶段推进、门禁、状态持久化 |
| 契约层 | `src/mathmodel_agent/contracts.py` | 每个阶段的可执行验收标准 |
| 工具层 | `src/mathmodel_agent/tools.py` | 沙箱化文件、Python、LaTeX |
| 模型层 | `src/mathmodel_agent/llm.py` | Claude tool-use 循环、缓存、transcript |
| 展示层 | `src/mathmodel_agent/report.py` | `RUN_REPORT.md` 与状态表 |

---

<a id="pipeline"></a>

## 六段流水线

| # | 阶段 | 使用的 Skill | 主要交付物 | 机器契约（失败即阻塞） | 人工确认问题 |
|---|---|---|---|---|---|
| 1 | 赛题分析 | `comp-prob-analysis` | `analysis/PROBLEM_ANALYSIS.md`<br>`analysis/FIGURE_MANIFEST.md` | ≥1000 字；含概述/子问题/变量/建模思路；≥3 张图规划 | 问题拆解与隐含假设是否与题意一致？ |
| 2 | 建模推导 | `comp-modeling` | `modeling/MODELING_REPORT.md` | ≥1800 字；含假设/符号/公式/约束/灵敏度；有结果预期 | 模型选型、关键假设与约束是否站得住脚？ |
| 3 | 编程求解 | `comp-code` | `code/*.py`<br>`results/all_results.json` | 有可运行入口；结果 JSON 非空；无 `NotImplementedError` | 结果是否通过约束审计与敏感性检查？ |
| 4 | 图表生成 | `paper-figure` | `figures/fig_*.pdf` | ≥3 张数据图；manifest 对账；文件非空 | 图表是否与结果一致、可印刷？ |
| 5 | 论文撰写 | `comp-paper-zh`<br>`comp-compile-zh` | `paper/main.tex`<br>`paper/main.pdf` | ≥3000 字；≥4 章；无 TODO；PDF ≥4 页 | 结构、页数、引用、结论是否达标？ |
| 6 | 海报输出 | `paper-poster` | `poster/poster.pdf`<br>`poster/speech.md` | 单页；竖版；1:√2；含团队姓名；含关键数字 | 是否高清、完整、不过度承诺？ |

> 阶段 5 把「写作」与「编译」合并为一次交付：只写 `.tex` 不算完成，必须真的生成 PDF。

---

<a id="quickstart"></a>

## 快速开始

### 0. 零 API Key：跑通内置示例

```bash
git clone https://github.com/yhsun060421/math-model-agent.git
cd math-model-agent
pip install -e .
mathmodel demo ./demo
mathmodel status ./demo
```

`mathmodel demo` 会复制一个完整的示例项目（赛题、代码、结果、图表、12 页论文、A0 海报），
逐段运行契约检查，并生成 `RUN_REPORT.md`。**不需要任何模型 API。**

### 1. 配置 Claude（可选，启用自动执行）

```bash
pip install -e ".[llm]"
export ANTHROPIC_API_KEY=sk-ant-...   # Windows PowerShell: $env:ANTHROPIC_API_KEY="..."
```

### 2. 新建项目

```bash
mathmodel init my-project \
  --problem problem.md \
  --name "我的建模题" \
  --competition cumcm \
  --team "张三:2024001:建模,李四:2024002:编程,王五:2024003:写作"
```

### 3. 逐段执行 + 人工确认

```bash
# 先生成阶段简报（不调用模型），确认方向
mathmodel run my-project --offline

# 调用 Claude 执行当前阶段
mathmodel run my-project

# 审查 analysis/ 下的交付物后裁决
mathmodel gate approve --note "问题拆解确认"
# 或退回
mathmodel gate revise --note "第二个子问题漏了约束条件"

# 重复直到第六段
mathmodel status my-project
mathmodel report my-project
```

### 4. 离线交给任意 Agent

没有 API Key，或想用 Claude Code / Codex / Cursor 执行：

```bash
mathmodel run my-project --offline
# 生成 .mathmodel/briefs/01-analyze.md
# 把该简报 + 项目目录交给你的 Agent，完成后执行：
mathmodel validate my-project --stage analyze
```

---

## CLI 一览

| 命令 | 作用 |
|---|---|
| `mathmodel init <dir> --problem <file>` | 初始化项目、配置、状态与目录 |
| `mathmodel run [dir]` | 执行当前阶段（Claude tool-use 循环） |
| `mathmodel run [dir] --offline` | 只生成阶段简报，不调用模型 |
| `mathmodel run [dir] --stage code` | 指定阶段执行 |
| `mathmodel run [dir] --retry` | 重跑被否决/阻塞的阶段 |
| `mathmodel status [dir]` | 查看六段状态、尝试次数、契约结果 |
| `mathmodel gate approve\|revise\|reject --note "..."` | 人工裁决 |
| `mathmodel validate [dir] [--stage X] [--json]` | 单独运行契约检查 |
| `mathmodel report [dir]` | 生成 `RUN_REPORT.md` |
| `mathmodel skills` | 查看 7 个 Skill 与阶段映射 |
| `mathmodel demo [dir]` | 复制示例并逐段验收 |

---

## 人工门禁

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running: mathmodel run
    running --> awaiting_gate: 契约通过
    running --> pending: 运行失败/契约未过
    awaiting_gate --> approved: gate approve
    awaiting_gate --> pending: gate revise
    awaiting_gate --> rejected: gate reject
    rejected --> pending: run --retry
    approved --> [*]: 最后一段完成
    approved --> pending: 下一段自动待执行
```

阶段推进的规则：

1. **契约先于门禁**：`finish_stage` 会再跑一次验收，不通过则停留在当前阶段。
2. **批准由人执行**：`gate approve` 是推进阶段的命令，由 CLI 调用。
3. **退回带反馈**：`gate revise --note` 的内容进入下一轮提示词，模型逐条回应。
4. **否决可重跑**：`gate reject` 把阶段标记为 `rejected`，需显式 `--retry`。
5. **全程留痕**：`.mathmodel/events.jsonl` 记录每次开始、验收、裁决与失败。

---

## 交付物契约

契约逐项检查交付物的内容，确认其足以支撑下一阶段。

<details>
<summary><b>展开查看每个阶段的检查项</b></summary>

### 赛题分析

- [x] `analysis/PROBLEM_ANALYSIS.md` 存在且 ≥1000 字
- [x] 包含赛题概述、子问题拆解、变量/符号、建模思路
- [x] `FIGURE_MANIFEST` 存在，且规划 ≥3 张图

### 建模推导

- [x] `modeling/MODELING_REPORT.md` 存在且 ≥1800 字
- [x] 包含模型假设、符号说明、模型公式、约束、灵敏度
- [x] 建议包含结果预期范围（warn）

### 编程求解

- [x] `code/` 下存在 `.py`，且无 `NotImplementedError`
- [x] `results/all_results.json` 可解析且非空
- [x] 入口脚本不比结果新（避免结果过期，warn）
- [x] 声明依赖（warn）

### 图表生成

- [x] `figures/` 下 ≥3 张 `fig_*` / `tikz_*` 图
- [x] 每张 >1KB
- [x] `FIGURE_MANIFEST` 中「数据图」章节的每张图都有文件
- [x] 优先矢量 PDF（warn）

### 论文撰写

- [x] `paper/main.tex` 存在，正文（含章节）≥3000 字
- [x] `\documentclass`、摘要、≥4 个章节文件
- [x] 无 TODO/TBD/占位符
- [x] `paper/main.pdf` 可解析且 ≥4 页（≥8 页为 warn）
- [x] `\cite` 有对应文献表（warn）

### 海报输出

- [x] `poster/poster.pdf` 单页、`%PDF` 可解析
- [x] 竖版（高 > 宽）
- [x] 高宽比 1:√2（±0.03）
- [x] 短边 ≥420mm（A2 及以上，warn）
- [x] 包含团队成员姓名（可提取文本时）
- [x] 提供 `poster/speech.md`（warn）

</details>

---

<a id="case"></a>

## 案例

仓库内置一个**可复现的教学示例**：波动电价下的微网源荷储滚动调度。
它使用 168 小时确定性数据，比较「日前固定购电」与「日内滚动调整」两种策略。

| 指标 | 日前固定 | 日内滚动 | 变化 |
|---|---:|---:|---:|
| 一周总成本 | 5182.46 万元 | 4716.88 万元 | **−465.59 万元（−8.98%）** |
| 应急购电量 | 7537.7 kWh | 2638.2 kWh | **−65.0%** |
| 平均购电价 | 375.34 元/MWh | 341.62 元/MWh | −33.72 |

敏感性分析显示，当更新预报误差从 0 增至 30% 时，节省率由 **13.68%** 单调降至 **0.11%**。
结论保留证据边界：**收益来自更准的信息，而不是「滚动」这个形式本身。**

示例的完整链路可直接查看：

```
examples/microgrid-rolling/
├── problem.md                  # 赛题
├── analysis/                   # 赛题分析 + 图表清单
├── modeling/                   # 建模报告（公式、假设、灵敏度）
├── code/main.py                # 纯标准库，一条命令复现
├── results/all_results.json    # 结构化结果（图、表、正文共用）
├── figures/fig_*.svg|pdf       # 3 张数据图
├── paper/main.pdf              # 12 页中文论文
├── poster/poster.pdf           # A0 竖版海报（课程作业原件）
└── RUN_REPORT.md               # 自动生成的运行报告
```

---

## 海报

本项目的课程作业海报为 **A0 竖版（841 × 1189 mm，1:√2）**，单页 PDF，
包含团队信息、方法、真实结果与证据边界。

<p align="center">
  <a href="release/数学建模中的人机协同_海报_孙毅恒_高海航_王璇羿.pdf">
    <img src="docs/assets/poster.png" alt="课程作业海报" width="560">
  </a>
</p>

<p align="center">
  <b><a href="release/数学建模中的人机协同_海报_孙毅恒_高海航_王璇羿.pdf">📄 下载高清海报 PDF</a></b>
  ·
  <a href="https://github.com/yhsun060421/math-model-agent/releases">📦 Release 发布包</a>
</p>

---

## 仓库结构

```text
math-model-agent/
├── src/mathmodel_agent/
│   ├── cli.py            # 命令行入口
│   ├── orchestrator.py   # 阶段推进与门禁
│   ├── stages.py         # 六段 Agent 规格
│   ├── contracts.py      # 机器契约
│   ├── tools.py          # 沙箱化工具
│   ├── prompts.py        # 提示词装配
│   ├── llm.py            # Claude tool-use 循环
│   ├── state.py          # 状态与事件
│   ├── report.py         # 运行报告
│   └── skills.py         # Skill 按阶段加载
├── skills/               # 实际使用的 7 个 SKILL.md
├── examples/
│   └── microgrid-rolling/  # 完整可复现示例（含论文与海报）
├── docs/
│   ├── ARCHITECTURE.md   # 架构与状态机
│   ├── STAGE_CONTRACTS.md# 契约细则
│   └── assets/           # Banner 与海报预览
├── tests/                # 26 个测试
├── release/              # 课程作业海报 PDF（Release 同款）
├── pyproject.toml
└── README.md
```

---

## 包含的 Skill

本仓库包含课程作业实际使用的 7 个 Skill：

| Skill | 阶段 | 作用 |
|---|---|---|
| `comp-prob-analysis` | 赛题分析 | 拆解子问题、定义变量、规划图表 |
| `comp-modeling` | 建模推导 | 建立模型、推导公式、设计灵敏度 |
| `comp-code` | 编程求解 | 实现代码、执行计算、汇总结果 |
| `paper-figure` | 图表生成 | 从结果生成出版级数据图 |
| `comp-paper-zh` | 论文撰写 | 按竞赛结构撰写中文论文 |
| `comp-compile-zh` | 论文撰写 | 编译 PDF 并检查格式合规 |
| `paper-poster` | 海报输出 | 生成 A 系列海报与讲解稿 |

这 7 份 `SKILL.md` 来自 [`math-model-skills`](https://github.com/yhsun060421/math-model-skills)，
版权归原作者所有，在本仓库中作为阶段参考手册使用；编排、契约、工具与示例为本仓库新增。

---

## 设计说明

- **六段闭环**：分析 → 建模 → 求解 → 图表 → 论文 → 海报，每段都有可验收的交付物。
- **核心零依赖**：CLI、状态机与契约只使用 Python 标准库；Claude 是可选依赖 `[llm]`。
- **单一事实源**：图、表与论文正文统一从 `results/all_results.json` 取数，保证数字一致。
- **门禁在 CLI**：阶段推进由 `mathmodel gate` 控制，执行记录写入状态与事件流。
- **海报独立成段**：论文完成后单独产出 A 系列单页海报与讲解稿。

---

## 路线图

- [x] 六段流水线、状态机、人工门禁
- [x] 机器契约与 `RUN_REPORT.md`
- [x] 7 个实际使用 Skill 的按阶段加载
- [x] 可复现示例（代码、结果、图表、论文、海报）
- [x] CI（Python 3.10–3.12）
- [ ] 更多赛项模板（国赛/美赛/华为杯/MathorCup）
- [ ] Docx 导出链路（`comp-paper-zh-docx`）
- [ ] 子问题并行执行（多 Agent）
- [ ] 真实赛题盲评集与契约校准
- [ ] 可选 Web UI（阶段看板）

---

## FAQ

<details>
<summary><b>必须要有 Anthropic API Key 吗？</b></summary>

不必须。`mathmodel demo`、`validate`、`status`、`report`、`run --offline` 都不调用模型。
只有 `mathmodel run`（不带 `--offline`）需要 Claude。离线简报可以交给任意具备文件与终端能力的 Agent。
</details>

<details>
<summary><b>支持哪些模型？</b></summary>

默认 `claude-opus-5-5`，可在 `mathmodel.json` 中修改 `model` 与 `effort`。
任何支持 tool use 的 Claude 模型都可以；代码使用官方 `anthropic` SDK。
</details>

<details>
<summary><b>如何保证数据与文献可追溯？</b></summary>

结果必须写入 `results/all_results.json`，图表从该文件读取，论文数字与图表引用需能对应到结果键。
契约会检查结果文件、图表清单与论文占位内容；人工门禁负责最终判断。
</details>

<details>
<summary><b>可以扩展新的建模阶段吗？</b></summary>

可以。在 `stages.py` 新增 `Stage`，在 `contracts.py` 注册对应检查，并在 `skills/` 放入
参考手册即可。具体字段与测试要求见 [`docs/STAGE_CONTRACTS.md`](docs/STAGE_CONTRACTS.md)。
</details>

<details>
<summary><b>示例论文的规模</b></summary>

示例用于演示完整链路与契约，保留了摘要、重述、分析、假设、模型、求解、检验、评价与参考文献，
共 12 页。真实项目在 `comp-paper-zh` 阶段会按赛项页数要求扩展。
</details>

---

## 贡献

欢迎 Issue 与 PR。请先阅读 [`CONTRIBUTING.md`](CONTRIBUTING.md)。

```bash
git clone https://github.com/yhsun060421/math-model-agent.git
cd math-model-agent
pip install -e ".[dev]"
pytest -q
mathmodel demo ./demo --force
```

提交前请确保：

- `pytest` 全绿；
- `mathmodel demo` 六段全绿；
- 新增阶段同时补 `contracts.py` 与测试；
- 不提交 API Key、运行 transcript 或大体积中间文件。

---

## 引用

```bibtex
@software{mathmodel_copilot_2026,
  title   = {MathModel Copilot: An Auditable Human-in-the-Loop Agent for Mathematical Modeling},
  author  = {Sun, Yiheng and Gao, Haihang and Wang, Xuanyi},
  year    = {2026},
  url     = {https://github.com/yhsun060421/math-model-agent},
  note    = {Course project built on math-model-skills}
}
```

---

## License

[MIT](LICENSE) © 2026 孙毅恒、高海航、王璇羿

`skills/` 下的 Skill 文档来自 [`math-model-skills`](https://github.com/yhsun060421/math-model-skills)，
遵循其原始授权；本仓库的编排代码、契约、工具与示例为新增内容。

---

<a id="poster"></a>

## 课程作业与证据

- **作业**：数学建模 Agent 期末汇报
- **团队**：孙毅恒 10241510445 · 高海航 10241510482 · 王璇羿 10241510495
- **海报**：A0 竖版，841 × 1189 mm，单页，1:√2
- **提交物**：本仓库 + [`Release v1.0.0`](https://github.com/yhsun060421/math-model-agent/releases/tag/v1.0.0) 中的海报 PDF

海报中的核心结论：**AI 是效率工具，人类决策决定质量上限。**
本仓库将这一结论落实到流程中：模型负责执行与产出，人负责批准与把关。

<p align="center">
  <sub>Built with Claude · 人机协同，从一条可验收的流水线开始</sub>
</p>
