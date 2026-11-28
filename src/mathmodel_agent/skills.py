"""Skill 知识库的定位、加载与按阶段装配。

Skill 在这里不是「被调用」的，而是作为阶段提示词的参考手册，
由 Agent 在需要时渐进加载（progressive disclosure）。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from .config import AgentConfig
from .stages import Stage


def _candidates() -> list[Path]:
    here = Path(__file__).resolve()
    repo = here.parents[2]  # src/mathmodel_agent/skills.py -> 仓库根
    return [
        Path(os.environ["MATHMODEL_SKILLS_DIR"]) if os.environ.get("MATHMODEL_SKILLS_DIR") else None,
        repo / "skills",
        Path.cwd() / "skills",
        here.parent / "skills",
        Path(sys.prefix) / "share" / "mathmodel-agent" / "skills",
    ]  # type: ignore[list-item]


def skills_root() -> Path:
    for candidate in _candidates():
        if candidate and (candidate / "comp-prob-analysis" / "SKILL.md").exists():
            return candidate
    raise FileNotFoundError(
        "找不到 skills/ 目录。请在仓库根目录运行，或设置环境变量 MATHMODEL_SKILLS_DIR。"
    )


def skill_path(name: str) -> Path:
    path = skills_root() / name / "SKILL.md"
    if not path.exists():
        raise FileNotFoundError(f"找不到 skill：{name}（{path}）")
    return path


def load_skill(name: str, budget: int = 120000) -> str:
    text = skill_path(name).read_text(encoding="utf-8", errors="ignore")
    if len(text) > budget:
        head = text[: int(budget * 0.8)]
        tail = text[-int(budget * 0.15) :]
        text = (
            head
            + f"\n\n[... 中间 {len(text) - len(head) - len(tail)} 字因预算被截断；"
            "需要细节时用 read_file 读取 skills/"
            + name
            + "/SKILL.md ...]\n\n"
            + tail
        )
    return text


def stage_skill_text(stage: Stage, config: AgentConfig) -> str:
    """把一个阶段引用的多个 skill 拼成参考手册。"""
    budget = max(4000, config.skill_char_budget // max(1, len(stage.skills)))
    parts = []
    for name in stage.skills:
        parts.append(
            f"\n\n===== 参考手册：{name} =====\n"
            f"（原文位于 skills/{name}/SKILL.md；以下是本阶段的操作依据）\n\n"
            + load_skill(name, budget)
        )
    return "".join(parts)


def inventory() -> list[dict[str, object]]:
    from .stages import STAGES

    rows: list[dict[str, object]] = []
    for directory in sorted(skills_root().iterdir()):
        skill_md = directory / "SKILL.md"
        if not skill_md.exists():
            continue
        used_by = [s.title for s in STAGES if directory.name in s.skills]
        rows.append(
            {
                "name": directory.name,
                "chars": len(skill_md.read_text(encoding="utf-8", errors="ignore")),
                "stages": "、".join(used_by) or "（未接入）",
            }
        )
    return rows
