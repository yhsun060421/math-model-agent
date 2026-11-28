"""六段式建模流水线的阶段定义。

每个阶段都是一份「Agent 规格」：目标、输入、交付物、机器可验证契约、人工确认点。
这是 Skill（说明文档）转化为 Agent（可执行状态机）的核心数据结构。
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Stage:
    key: str
    index: int
    title: str
    subtitle: str
    skills: tuple[str, ...]
    goal: str
    inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    contract: str
    gate_question: str
    done_definition: str

    @property
    def skill_label(self) -> str:
        return " + ".join(self.skills)


STAGES: tuple[Stage, ...] = (
    Stage(
        key="analyze",
        index=1,
        title="赛题分析",
        subtitle="把题目拆成可检验的问题",
        skills=("comp-prob-analysis",),
        goal=(
            "逐句读取赛题原文，拆解全部子问题，明确目标、边界、评价标准与可用信息；"
            "建立变量/符号表、数据需求清单、建模路线与图表预规划。"
            "所有数字与约束必须能回溯到题面，禁止虚构数据。"
        ),
        inputs=("problem.md",),
        outputs=("analysis/PROBLEM_ANALYSIS.md", "analysis/FIGURE_MANIFEST.md"),
        contract="analyze",
        gate_question="问题拆解、隐含假设与评价标准是否与题意一致？",
        done_definition=(
            "每个子问题都有输入、输出、约束与验收标准；"
            "图表清单中的每张图都有唯一 fig_/tikz_ 前缀与用途。"
        ),
    ),
    Stage(
        key="model",
        index=2,
        title="建模推导",
        subtitle="把问题变成可求解的模型",
        skills=("comp-modeling",),
        goal=(
            "基于赛题分析报告，为每个子问题选择并论证模型；写出假设、符号说明、"
            "目标函数、约束条件、求解算法与检验方案。优化类必须说明约束如何进入求解器，"
            "并给出参数口径表、结果预期范围与灵敏度方向。"
        ),
        inputs=("analysis/PROBLEM_ANALYSIS.md", "analysis/FIGURE_MANIFEST.md"),
        outputs=("modeling/MODELING_REPORT.md",),
        contract="model",
        gate_question="模型选型、关键假设与约束是否站得住脚？",
        done_definition=(
            "每个子问题都有模型公式或明确算法；假设可参数化；"
            "给出灵敏度分析设计与结果预期范围。"
        ),
    ),
    Stage(
        key="code",
        index=3,
        title="编程求解",
        subtitle="把模型变成可复现的结果",
        skills=("comp-code",),
        goal=(
            "按建模报告实现可运行代码，逐子问题求解并保存结构化结果。"
            "每问完成后执行约束审计、量纲/口径一致性与敏感性检查；"
            "禁止把大数组直接打印进上下文，只输出结论与关键指标。"
        ),
        inputs=("modeling/MODELING_REPORT.md", "problem.md"),
        outputs=("code/main.py", "results/all_results.json"),
        contract="code",
        gate_question="结果是否通过约束审计、口径一致性与敏感性检查？",
        done_definition=(
            "code/ 可一条命令复现；results/all_results.json 覆盖每个子问题；"
            "关键约束在求解器中生效而非事后配平。"
        ),
    ),
    Stage(
        key="figures",
        index=4,
        title="图表生成",
        subtitle="把结果变成可读的证据",
        skills=("paper-figure",),
        goal=(
            "依据赛题分析阶段的 FIGURE_MANIFEST 生成出版级数据图。"
            "图必须从结果文件读取数据，不得硬编码数字；坐标轴、单位、图例、"
            "误差线与子图标签齐全；优先输出矢量 PDF。"
        ),
        inputs=("results/all_results.json", "analysis/FIGURE_MANIFEST.md"),
        outputs=("figures/",),
        contract="figures",
        gate_question="图表是否与结果一致、可印刷、且每张都服务于一个论点？",
        done_definition=(
            "至少 3 张数据图；manifest 中每张数据图都有对应文件；"
            "图中数字与 results/all_results.json 一致。"
        ),
    ),
    Stage(
        key="paper",
        index=5,
        title="论文撰写",
        subtitle="把证据组织成可评审的论证",
        skills=("comp-paper-zh", "comp-compile-zh"),
        goal=(
            "按竞赛规范撰写完整中文论文：摘要、问题重述、模型假设、符号说明、"
            "逐问建模与求解、检验与灵敏度、模型评价、参考文献、附录。"
            "正文结论必须由 results 与 figures 支撑，引用必须真实可查。"
            "最后编译为 PDF 并检查页数、匿名与格式合规。"
        ),
        inputs=("modeling/MODELING_REPORT.md", "results/all_results.json", "figures/"),
        outputs=("paper/main.tex", "paper/main.pdf", "paper/sections/"),
        contract="paper",
        gate_question="论文结构、页数、引用与结论是否达到竞赛提交标准？",
        done_definition=(
            "main.pdf 可打开且页数达标；章节完整；无 TODO/占位；"
            "每张图被正文引用并解释；摘要包含方法与关键数字。"
        ),
    ),
    Stage(
        key="poster",
        index=6,
        title="海报输出",
        subtitle="把论文压缩成一张可讲述的图",
        skills=("paper-poster",),
        goal=(
            "从已编译论文提炼一条叙事主线，生成 A 系列竖版单页海报（1:√2）。"
            "必须包含团队名称/成员姓名学号、问题、方法、关键结果、结论与边界；"
            "输出高清 PDF 与 60–120 秒讲解稿。"
        ),
        inputs=("paper/main.pdf", "paper/main.tex", "results/all_results.json"),
        outputs=("poster/poster.pdf", "poster/speech.md"),
        contract="poster",
        gate_question="海报是否单页 A 系列竖版、高清、信息完整且不过度承诺？",
        done_definition=(
            "单页竖版 PDF；高宽比 1.414±0.03；包含团队信息与至少 1 个关键结果；"
            "结论有证据边界说明。"
        ),
    ),
)

STAGE_BY_KEY: dict[str, Stage] = {s.key: s for s in STAGES}
STAGE_KEYS: tuple[str, ...] = tuple(s.key for s in STAGES)


def get_stage(key: str) -> Stage:
    try:
        return STAGE_BY_KEY[key]
    except KeyError as exc:
        raise KeyError(f"未知阶段：{key}（可选：{', '.join(STAGE_KEYS)}）") from exc


def next_stage(key: str) -> Stage | None:
    stage = get_stage(key)
    if stage.index >= len(STAGES):
        return None
    return STAGES[stage.index]
