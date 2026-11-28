"""状态机测试：门禁、退回、否决与重跑。"""

from __future__ import annotations

from pathlib import Path

import pytest

from mathmodel_agent.config import AgentConfig
from mathmodel_agent.state import RunState, StateError


def _state(tmp_path: Path) -> RunState:
    (tmp_path / "problem.md").write_text("# 题目\n", encoding="utf-8")
    AgentConfig(name="测试项目").save(tmp_path)
    return RunState.create(tmp_path, "测试项目")


def test_initial_state(tmp_path: Path) -> None:
    state = _state(tmp_path)
    assert state.current_key == "analyze"
    assert state.data["status"] == "active"
    assert state.stage("analyze")["status"] == "pending"


def test_approve_advances(tmp_path: Path) -> None:
    state = _state(tmp_path)
    state.mark_running("analyze")
    state.mark_awaiting_gate("analyze", {"ok": True}, "完成")
    message = state.gate("approve", "确认")
    assert "建模推导" in message
    assert state.current_key == "model"
    assert state.stage("analyze")["status"] == "approved"
    assert state.stage("model")["status"] == "pending"


def test_revise_returns_to_pending(tmp_path: Path) -> None:
    state = _state(tmp_path)
    state.mark_running("analyze")
    state.mark_awaiting_gate("analyze", {"ok": True})
    state.gate("revise", "变量表缺单位")
    assert state.current_key == "analyze"
    assert state.stage("analyze")["status"] == "pending"
    assert state.stage("analyze")["gate"]["note"] == "变量表缺单位"


def test_reject_and_retry(tmp_path: Path) -> None:
    state = _state(tmp_path)
    state.mark_running("analyze")
    state.mark_awaiting_gate("analyze", {"ok": True})
    state.gate("reject", "方向错误")
    assert state.stage("analyze")["status"] == "rejected"
    ok, reason = state.can_run("analyze")
    assert not ok and "否决" in reason
    state.force_retry("analyze")
    assert state.stage("analyze")["status"] == "pending"


def test_gate_requires_awaiting(tmp_path: Path) -> None:
    state = _state(tmp_path)
    with pytest.raises(StateError):
        state.gate("approve")


def test_cannot_run_approved_or_awaiting(tmp_path: Path) -> None:
    state = _state(tmp_path)
    state.mark_running("analyze")
    state.mark_awaiting_gate("analyze", {"ok": True})
    ok, reason = state.can_run("analyze")
    assert not ok and "人工确认" in reason
    state.gate("approve")
    ok, reason = state.can_run("analyze")
    assert not ok and "已通过" in reason
