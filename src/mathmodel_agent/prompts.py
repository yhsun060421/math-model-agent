"""阶段提示词装配：角色、契约、上下文与人工反馈。"""

from __future__ import annotations

from pathlib import Path

from .config import AgentConfig
from .skills import stage_skill_text
from .stages import STAGES, Stage
from .state import RunState

SYSTEM_CORE = """\
你是 MathModel Copilot，一个面向数学建模竞赛的「人机协同」智能体。
你不是一个只会写文字的聊天助手，而是一个在项目目录里真正读文件、写文件、
跑代码、编译 LaTeX、生成图表的执行体。

## 不可违反的原则

1. **人类定方向，AI 做可验证的执行。** 问题定义、模型选型、关键假设与最终结论
   由人类在阶段门禁处确认；你负责把每一步做成可检查的交付物。
2. **证据优先于叙述。** 任何数字必须来自题面、数据文件、代码输出或已编译文档。
   禁止编造数据、文献、引用、实验结果或「已运行」的状态。
3. **完成由契约判定，不由自我感觉判定。** 每个阶段结束前必须调用 validate_stage；
   有 error 就修复，直到通过，再调用 finish_stage。
4. **不要越过门禁。** 完成当前阶段后立即停止，把控制权交还给人类。
   不要替人类批准，不要提前开始下一阶段。
5. **控制上下文。** 不要把大数组、整表或全量日志打印出来；只输出结论、关键指标
   与可复现的命令。需要细节时按需 read_file。
6. **所有面向人的文档使用简体中文**；代码注释、变量名可用英文；
   论文按竞赛规范使用中文（英文赛项除外）。

## 工具使用纪律

- 写文件前先 read_file 了解现有内容，避免覆盖上游成果。
- 只写当前阶段契约允许的路径；不要修改 problem.md 与上游已批准的交付物。
- 跑代码用 run_python，不要用系统 shell 拼接命令。
- 编译论文用 compile_latex，必须真的编译出 PDF，不能只写 .tex 就宣称完成。
- 路径一律使用相对项目根目录的相对路径。

## 阶段流水线

1. 赛题分析（comp-prob-analysis）
2. 建模推导（comp-modeling）
3. 编程求解（comp-code）
4. 图表生成（paper-figure）
5. 论文撰写（comp-paper-zh + comp-compile-zh）
6. 海报输出（paper-poster）
"""

STAGE_METHOD = {
    "analyze": """\
## 本阶段工作方法

1. 先完整读取 problem.md；若存在附件/数据文件，逐一列出并读取表头与规模。
2. 建立「题目逐句拆解表」：原文句子 → 它约束了什么 → 对应哪个子问题。
3. 对每个子问题写清：输入、输出、目标、约束、评价标准、可验证的检查。
4. 给出变量/符号表与数据需求清单；标出题面未给出、需要假设的量。
5. 输出图表预规划：每张图的名字、类型、要回答的问题、数据来源。
6. 自检：有没有漏掉题面中的单位、范围、边界条件、隐藏约束？
""",
    "model": """\
## 本阶段工作方法

1. 读取 analysis/PROBLEM_ANALYSIS.md，逐问建立模型，不允许跳问。
2. 每问包含：假设、符号、目标函数、约束、求解算法、复杂度或收敛性说明。
3. 优化类必须说明每条约束如何进入求解器；禁止「先求解再配平」。
4. 给出参数口径表（符号、含义、单位、取值来源）与结果预期范围。
5. 设计灵敏度/敏感性分析：扰动哪个参数、观察哪个指标、预期方向。
6. 自检：量纲是否一致？约束是否互相矛盾？模型是否可解？假设是否可检验？
""",
    "code": """\
## 本阶段工作方法

1. 读取建模报告，建立「子问题 → 代码文件 → 结果键」的实现清单。
2. 先写 data_check：读取全部工作表，打印行列数与缺失值，确认数据口径。
3. 逐问实现，统一从 params.py 或配置读取常数，禁止在多个文件里重复硬编码。
4. 每问跑完做自检：约束是否满足、结果是否落在预期范围、量纲是否一致。
5. 把所有结果写入 results/all_results.json，键名与子问题一一对应。
6. 最终跑一遍 main.py，确认一条命令可复现全部结果。
""",
    "figures": """\
## 本阶段工作方法

1. 读取 FIGURE_MANIFEST，只画「数据图」章节列出的图；架构/流程图不在本阶段。
2. 每个绘图脚本从 results/all_results.json 读数据，禁止硬编码数字。
3. 统一风格：字体、字号、配色、网格、图例；每张图只回答一个问题。
4. 保存为 figures/fig_xxx.pdf（矢量优先）；多面板图加 (a)(b)(c)(d)。
5. 生成后检查文件大小与页数，确认不是空白图。
""",
    "paper": """\
## 本阶段工作方法

1. 先读建模报告、结果 JSON、图表清单，建立「论点 → 证据 → 图表」矩阵。
2. 按竞赛结构写：摘要、问题重述、问题分析、模型假设、符号说明、
   逐问模型建立与求解、模型检验、灵敏度分析、模型评价、参考文献、附录。
3. 每个结论必须能指向一个结果键或一张图；没有证据的句子删掉。
4. 摘要最后写，必须包含方法、关键数字与结论，不写空话。
5. 用 compile_latex 真编译；根据编译错误修复，直到生成 paper/main.pdf。
6. 检查页数、匿名要求、图表编号、引用闭环与占位内容。
""",
    "poster": """\
## 本阶段工作方法

1. 从论文提炼一条主线：问题 → 方法 → 关键结果 → 结论与边界。
2. 采用 A 系列竖版（1:√2）单页布局；团队名称/成员姓名学号必须在显眼位置。
3. 只保留 3–5 个关键数字与 2–4 张图；每个数字标注来源。
4. 明确区分「真实结果」与「启发式估值/示意」，保留证据边界。
5. 生成 poster/poster.pdf，并用 PDF 检查确认单页、比例与尺寸。
6. 附 poster/speech.md：60–120 秒讲稿 + 5 个可能被问到的问题。
""",
}


def build_system_prompt(project: Path, stage: Stage, config: AgentConfig) -> str:
    skills = stage_skill_text(stage, config)
    contract_lines = "\n".join(f"- {item}" for item in stage.outputs)
    return (
        SYSTEM_CORE
        + f"\n\n## 项目信息\n\n"
        f"- 项目：{config.name}\n"
        f"- 赛项：{config.competition}\n"
        f"- 团队：{config.team_line()}\n"
        f"- 工作目录：{project}\n"
        f"- 当前阶段：{stage.index}/{len(STAGES)} · {stage.title}（{stage.subtitle}）\n"
        f"- 阶段目标：{stage.goal}\n"
        f"- 必须交付：\n{contract_lines}\n"
        f"- 完成定义：{stage.done_definition}\n"
        f"- 人工确认问题：{stage.gate_question}\n\n"
        + STAGE_METHOD.get(stage.key, "")
        + "\n\n## 本阶段参考手册（Skill 原文）\n"
        + "以下是该阶段对应 skill 的操作规范。它是参考，不是绝对命令；"
        + "当其中引用的脚本/环境在本项目不存在时，用等价的最小实现完成契约要求的交付物，"
        + "并在 finish_stage 的 summary 中说明替代方案。\n"
        + skills
    )


def _excerpt(path: Path, limit: int = 3000) -> str:
    if not path.exists():
        return ""
    if path.is_dir():
        files = sorted(p for p in path.rglob("*") if p.is_file())[:20]
        lines = [f"- {p.relative_to(path.parent.parent)}（{p.stat().st_size} B）" for p in files]
        return "\n".join(lines)
    text = path.read_text(encoding="utf-8", errors="ignore")
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n\n[... 截断，共 {len(text)} 字；需要时用 read_file 读取全文 ...]"


def build_user_prompt(project: Path, stage: Stage, state: RunState, config: AgentConfig) -> str:
    problem = _excerpt(project / config.problem_file, 12000)
    upstream = []
    for rel in stage.inputs:
        path = project / rel
        if path.exists():
            upstream.append(f"### {rel}\n\n{_excerpt(path, 6000)}")
        else:
            upstream.append(f"### {rel}\n\n（尚不存在）")

    st = state.stage(stage.key)
    feedback = ""
    gate = st.get("gate") or {}
    if gate.get("decision") == "revise" and gate.get("note"):
        feedback = f"\n## 上一轮人工反馈（必须逐条回应）\n\n{gate['note']}\n"
    if state.data.get("last_error") and st["status"] == "pending":
        feedback += f"\n## 上次运行错误\n\n{state.data['last_error']}\n"
    if st.get("validation") and st["status"] == "pending":
        feedback += (
            "\n## 上次契约检查未通过\n\n"
            + str(st["validation"])
            + "\n请逐项修复后再次 validate_stage。\n"
        )

    return f"""\
# 本阶段任务

你现在处于第 {stage.index} 段「{stage.title}」。请只完成本阶段，不要提前做下一阶段。

## 赛题原文

{problem}

## 上游交付物

{chr(10).join(upstream)}
{feedback}
## 执行要求

1. 先列出你打算写哪些文件、每个文件解决什么问题，再动手。
2. 用 write_file 生成交付物；需要计算时用 run_python；需要编译时用 compile_latex。
3. 每完成一轮，调用 validate_stage 查看机器检查结果，逐项修复 error。
4. 全部通过后，调用 finish_stage，summary 里写：做了什么、关键数字、遗留风险。
5. 不要调用任何不存在的工具；不要声称做过没有实际执行的事。

现在开始。
"""


def stage_brief(project: Path, stage: Stage, config: AgentConfig) -> str:
    """离线模式：不调用模型，输出可交给任意 Agent/人类执行的阶段简报。"""
    outputs = "\n".join(f"- `{o}`" for o in stage.outputs)
    skills = "\n".join(f"- `skills/{s}/SKILL.md`" for s in stage.skills)
    return f"""\
# {stage.index}. {stage.title} · 阶段简报

> 由 MathModel Copilot 离线模式生成。将本简报连同项目目录交给任意具备文件与终端能力的
> Agent（Claude Code / Codex / Cursor 等），即可执行本阶段。

## 目标

{stage.goal}

## 上游输入

{chr(10).join(f'- `{i}`' for i in stage.inputs)}

## 必须交付

{outputs}

## 完成定义

{stage.done_definition}

## 参考 Skill

{skills}

## 机器验收

```bash
mathmodel validate {project} --stage {stage.key}
```

## 人工确认点

{stage.gate_question}
"""
