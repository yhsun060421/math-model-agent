"""端到端契约测试：内置示例必须六段全绿。"""

from __future__ import annotations

from pathlib import Path

import pytest

from mathmodel_agent.config import AgentConfig
from mathmodel_agent.contracts import validate
from mathmodel_agent.stages import STAGE_KEYS


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "microgrid-rolling"


@pytest.mark.parametrize("stage", STAGE_KEYS)
def test_example_passes_all_contracts(stage: str) -> None:
    config = AgentConfig.load(EXAMPLE)
    result = validate(stage, EXAMPLE, config)
    assert result.ok, result.summary()
    assert result.errors == []


def test_missing_project_fails() -> None:
    config = AgentConfig.load(EXAMPLE)
    result = validate("analyze", EXAMPLE / "does-not-exist", config)
    assert not result.ok
    assert any("赛题分析报告存在" in c.name for c in result.errors)


def test_manifest_parsing_counts_three_figures() -> None:
    from mathmodel_agent.contracts import _manifest_data_entries

    data, other = _manifest_data_entries(EXAMPLE / "analysis" / "FIGURE_MANIFEST.md")
    assert data == ["fig_load_pv", "fig_strategy_cost", "fig_sensitivity"]
    assert "tikz_pipeline" in other
