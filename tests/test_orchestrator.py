"""编排器测试：禁止跳阶段、离线简报与门禁推进。"""

from __future__ import annotations

from pathlib import Path

import pytest

from mathmodel_agent.orchestrator import gate, init_project, run, status
from mathmodel_agent.state import StateError


def _project(tmp_path: Path) -> Path:
    problem = tmp_path / "p.md"
    problem.write_text("# 题目\n", encoding="utf-8")
    return init_project(tmp_path / "proj", problem, name="测试")


def test_cannot_skip_stage(tmp_path: Path) -> None:
    project = _project(tmp_path)
    with pytest.raises(StateError, match="不能跳阶段"):
        run(project, "code", offline=True)


def test_offline_run_writes_brief(tmp_path: Path) -> None:
    project = _project(tmp_path)
    path = run(project, offline=True)
    assert Path(path).exists()
    assert "赛题分析" in Path(path).read_text(encoding="utf-8")


def test_gate_advances_status(tmp_path: Path) -> None:
    project = _project(tmp_path)
    from mathmodel_agent.config import AgentConfig
    from mathmodel_agent.state import RunState

    state = RunState.load(project)
    state.mark_running("analyze")
    state.mark_awaiting_gate("analyze", {"ok": True}, "完成")
    message = gate(project, "approve", "确认")
    assert "建模推导" in message
    info = status(project)
    assert info["current_stage"]["key"] == "model"
    assert AgentConfig.load(project).name == "测试"
