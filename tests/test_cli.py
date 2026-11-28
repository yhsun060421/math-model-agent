"""CLI 与 Skill 装配测试。"""

from __future__ import annotations

import json
from pathlib import Path

from mathmodel_agent.cli import main
from mathmodel_agent.skills import inventory, load_skill


def test_init_and_offline_run(tmp_path: Path) -> None:
    problem = tmp_path / "problem.txt"
    problem.write_text("某赛题\n", encoding="utf-8")
    project = tmp_path / "proj"
    assert main(["init", str(project), "--problem", str(problem), "--team", "张三:001:建模"]) == 0
    assert (project / "mathmodel.json").exists()
    assert (project / ".mathmodel" / "state.json").exists()
    assert main(["run", str(project), "--offline"]) == 0
    brief = project / ".mathmodel" / "briefs" / "01-analyze.md"
    assert brief.exists()
    assert "赛题分析" in brief.read_text(encoding="utf-8")


def test_status_json(tmp_path: Path, capsys) -> None:
    project = tmp_path / "proj"
    assert main(["init", str(project)]) == 0
    capsys.readouterr()
    assert main(["status", str(project), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["current_stage"]["key"] == "analyze"


def test_seven_skills_loaded() -> None:
    rows = inventory()
    assert len(rows) == 7
    names = {row["name"] for row in rows}
    assert names == {
        "comp-prob-analysis",
        "comp-modeling",
        "comp-code",
        "paper-figure",
        "comp-paper-zh",
        "comp-compile-zh",
        "paper-poster",
    }
    assert "赛题分析" in load_skill("comp-prob-analysis")[:2000]
