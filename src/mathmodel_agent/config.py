"""运行配置：项目元信息、模型参数与团队信息。"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

CONFIG_FILENAME = "mathmodel.json"


@dataclass
class TeamMember:
    """团队成员。"""

    name: str
    student_id: str = ""
    role: str = ""


@dataclass
class AgentConfig:
    """一个建模项目的全部可配置项。"""

    name: str = "未命名建模项目"
    competition: str = "custom"  # cumcm / mcm / huawei / mathorcup / stats / custom
    language: str = "zh"
    problem_file: str = "problem.md"
    team: list[TeamMember] = field(default_factory=list)
    advisor: str = ""

    # 模型参数
    model: str = "claude-opus-5-5"
    effort: str = "high"  # low | medium | high | xhigh | max
    max_tokens: int = 32000
    max_iterations: int = 40
    skill_char_budget: int = 120000

    # 运行参数
    python_executable: str = "python"
    latex_engine: str = "xelatex"  # xelatex | pdflatex | latexmk
    command_timeout_sec: int = 900
    min_data_figures: int = 3

    @classmethod
    def load(cls, project: Path) -> "AgentConfig":
        path = project / CONFIG_FILENAME
        if not path.exists():
            raise FileNotFoundError(f"找不到配置文件：{path}")
        raw: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        team = [TeamMember(**item) for item in raw.pop("team", [])]
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        clean = {k: v for k, v in raw.items() if k in known}
        return cls(team=team, **clean)

    def save(self, project: Path) -> None:
        path = project / CONFIG_FILENAME
        data = asdict(self)
        data["team"] = [asdict(m) for m in self.team]
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def team_line(self) -> str:
        if not self.team:
            return "（未填写团队信息）"
        return "、".join(
            f"{m.name}{(' ' + m.student_id) if m.student_id else ''}" for m in self.team
        )
