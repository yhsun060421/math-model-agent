"""编排器：初始化、阶段执行、人工门禁、验收与报告。"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Callable

from .config import CONFIG_FILENAME, AgentConfig, TeamMember
from .contracts import validate as run_validation
from .llm import StageRun, run_stage as llm_run_stage
from .prompts import stage_brief
from .stages import STAGES, STAGE_BY_KEY, get_stage
from .state import RunState, StateError, now_iso

EventFn = Callable[[str, str], None]

PROJECT_DIRS = (
    "analysis",
    "modeling",
    "code",
    "results",
    "figures",
    "paper/sections",
    "poster",
)

GITIGNORE = """\
# MathModel Copilot 运行产物
.mathmodel/transcripts/
.mathmodel/briefs/
*.aux
*.log
*.out
*.toc
*.spl
*.fls
*.fdb_latexmk
"""


def init_project(
    dest: Path,
    problem: Path | None,
    name: str | None = None,
    competition: str = "custom",
    team: list[TeamMember] | None = None,
    force: bool = False,
) -> Path:
    dest = dest.resolve()
    if dest.exists() and any(dest.iterdir()) and not force:
        raise FileExistsError(f"目录非空：{dest}。使用 --force 覆盖。")
    dest.mkdir(parents=True, exist_ok=True)
    for rel in PROJECT_DIRS:
        (dest / rel).mkdir(parents=True, exist_ok=True)

    problem_text = ""
    if problem:
        problem_text = problem.read_text(encoding="utf-8", errors="ignore")
    elif (dest / "problem.md").exists():
        problem_text = (dest / "problem.md").read_text(encoding="utf-8", errors="ignore")
    if not problem_text:
        problem_text = "# 赛题\n\n> 请把赛题原文粘贴到这里，保留全部附件说明、单位与约束。\n"
    (dest / "problem.md").write_text(problem_text, encoding="utf-8")

    config = AgentConfig(
        name=name or dest.name,
        competition=competition,
        team=team or [],
    )
    config.save(dest)

    gitignore = dest / ".gitignore"
    if not gitignore.exists():
        gitignore.write_text(GITIGNORE, encoding="utf-8")

    state_path = dest / ".mathmodel" / "state.json"
    if state_path.exists() and not force:
        raise FileExistsError(f"已存在运行状态：{state_path}")
    if state_path.exists():
        state_path.unlink()
    RunState.create(dest, config.name)
    return dest


def load(project: Path) -> tuple[AgentConfig, RunState]:
    project = project.resolve()
    return AgentConfig.load(project), RunState.load(project)


def run(
    project: Path,
    stage_key: str | None = None,
    offline: bool = False,
    retry: bool = False,
    on_event: EventFn | None = None,
) -> StageRun | Path:
    project = project.resolve()
    config, state = load(project)
    key = stage_key or state.current_key
    stage = get_stage(key)

    if stage_key and stage_key != state.current_key:
        prior = STAGES[: stage.index - 1]
        unfinished = [s.title for s in prior if state.stage(s.key)["status"] != "approved"]
        if unfinished:
            raise StateError(
                "不能跳阶段：前置阶段尚未批准（" + "、".join(unfinished) + "）"
            )

    if retry:
        state.force_retry(key)
    ok, reason = state.can_run(key)
    if not ok:
        raise StateError(reason)

    if offline:
        directory = project / ".mathmodel" / "briefs"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{stage.index:02d}-{stage.key}.md"
        path.write_text(stage_brief(project, stage, config), encoding="utf-8")
        state.log("stage_brief", key, str(path.relative_to(project)))
        return path

    state.mark_running(key)
    try:
        result = llm_run_stage(project, stage, state, config, on_event)
    except Exception as exc:
        state.mark_failed(key, f"{type(exc).__name__}: {exc}")
        raise

    validation = run_validation(key, project, config)
    if not validation.ok:
        state.mark_failed(key, "finish_stage 后契约复核失败：" + validation.summary())
        raise StateError("阶段执行完毕但契约复核失败：\n" + validation.summary())

    state.mark_awaiting_gate(key, validation.to_dict(), result.summary)
    return result


def gate(project: Path, decision: str, note: str = "") -> str:
    _, state = load(project)
    return state.gate(decision, note)


def status(project: Path) -> dict[str, Any]:
    config, state = load(project)
    stage = get_stage(state.current_key)
    st = state.stage(state.current_key)
    return {
        "project": config.name,
        "competition": config.competition,
        "team": config.team_line(),
        "status": state.data["status"],
        "current_stage": {
            "key": stage.key,
            "index": stage.index,
            "title": stage.title,
            "status": st["status"],
            "attempts": st["attempts"],
            "gate": st.get("gate"),
            "validation": st.get("validation"),
            "summary": st.get("summary"),
        },
        "next_action": _next_action(state),
        "table": state.table(),
    }


def _next_action(state: RunState) -> str:
    st = state.stage(state.current_key)
    if state.data["status"] == "completed":
        return "全部完成，可执行 mathmodel report 生成交付报告。"
    if st["status"] == "awaiting_gate":
        return "等待人工确认：mathmodel gate approve|revise|reject --note '...'"
    if st["status"] == "running":
        return "阶段正在运行；若已中断，用 mathmodel run --retry。"
    if st["status"] == "rejected":
        return "阶段被否决：mathmodel run --retry"
    return "执行当前阶段：mathmodel run（需 ANTHROPIC_API_KEY）；或 --offline 生成简报。"


def validate(project: Path, stage_key: str | None = None) -> dict[str, Any]:
    config, state = load(project)
    key = stage_key or state.current_key
    result = run_validation(key, project, config)
    return result.to_dict() | {"summary": result.summary()}


def report(project: Path) -> Path:
    project = project.resolve()
    config, state = load(project)
    lines: list[str] = []
    lines.append(f"# {config.name} · 运行报告\n")
    lines.append(f"> 生成时间：{now_iso()}  ")
    lines.append(f"> 赛项：`{config.competition}` · 团队：{config.team_line()}\n")

    lines.append("## 流水线状态\n")
    lines.append("| 阶段 | 状态 | 尝试 | 契约 | 人工裁决 |")
    lines.append("|---|---|---|---|---|")
    icons = {
        "pending": "○ 待执行",
        "running": "◐ 运行中",
        "awaiting_gate": "◉ 待确认",
        "approved": "● 已通过",
        "rejected": "✕ 已否决",
        "blocked": "■ 阻塞",
    }
    for s in STAGES:
        st = state.data["stages"][s.key]
        val = st.get("validation") or {}
        v = "✅" if val.get("ok") else (f"❌ {val.get('errors', 0)}" if val else "—")
        gate = (st.get("gate") or {}).get("decision", "—")
        lines.append(f"| {s.index}. {s.title} | {icons.get(st['status'], st['status'])} | {st['attempts']} | {v} | {gate} |")

    lines.append("\n## 阶段详情\n")
    for s in STAGES:
        st = state.data["stages"][s.key]
        lines.append(f"### {s.index}. {s.title}\n")
        if st.get("summary"):
            lines.append(f"- 摘要：{st['summary']}")
        lines.append(f"- 状态：`{st['status']}`，尝试 {st['attempts']} 次")
        gate = st.get("gate")
        if gate:
            lines.append(f"- 人工裁决：**{gate['decision']}**（{gate.get('at', '')}）{gate.get('note', '')}")
        artifacts = _artifacts(project, s.outputs)
        lines.append("- 交付物：")
        if artifacts:
            for path, size in artifacts:
                lines.append(f"  - `{path}`（{_human_size(size)}）")
        else:
            lines.append("  - （尚无）")
        val = st.get("validation") or {}
        checks = val.get("checks") or []
        failed = [c for c in checks if not c["ok"] and c["level"] == "error"]
        warned = [c for c in checks if not c["ok"] and c["level"] == "warn"]
        if failed:
            lines.append("- 未通过：")
            for c in failed:
                lines.append(f"  - ❌ {c['name']}：{c['detail']}")
        if warned:
            lines.append("- 警告：")
            for c in warned:
                lines.append(f"  - ⚠️ {c['name']}：{c['detail']}")
        lines.append("")

    usage = _usage_totals(project)
    if usage:
        lines.append("## Token 用量\n")
        lines.append("| 项目 | 数量 |")
        lines.append("|---|---|")
        for k, v in usage.items():
            lines.append(f"| {k} | {v:,} |")
        lines.append("")

    lines.append("## 事件时间线\n")
    for event in state.events()[-40:]:
        stage = event.get("stage") or "-"
        lines.append(f"- `{event['at']}` · **{event['event']}** · {stage} · {event.get('detail', '')}")

    lines.append("\n---\n")
    lines.append("本报告由 MathModel Copilot 自动生成；它记录事实，不替代人工评审。\n")
    path = project / "RUN_REPORT.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def _artifacts(project: Path, outputs: tuple[str, ...]) -> list[tuple[str, int]]:
    found: list[tuple[str, int]] = []
    seen: set[str] = set()
    for rel in outputs:
        path = project / rel
        if path.is_file():
            key = str(path.relative_to(project))
            if key not in seen:
                found.append((key, path.stat().st_size))
                seen.add(key)
        elif path.is_dir():
            for item in sorted(path.rglob("*")):
                if item.is_file() and item.stat().st_size > 0:
                    key = str(item.relative_to(project))
                    if key not in seen:
                        found.append((key, item.stat().st_size))
                        seen.add(key)
    return found


def _usage_totals(project: Path) -> dict[str, int]:
    total: dict[str, int] = {}
    directory = project / ".mathmodel" / "transcripts"
    if not directory.exists():
        return total
    for path in directory.glob("*.json"):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        for key, value in (data.get("usage") or {}).items():
            total[key] = total.get(key, 0) + int(value or 0)
    return {k: v for k, v in total.items() if v}


def _human_size(size: int) -> str:
    units = ["B", "KB", "MB", "GB"]
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{size} B"


def demo(dest: Path, force: bool = False) -> Path:
    """把内置示例复制成一个可运行项目，并跑一遍验收。"""
    source = Path(__file__).resolve().parents[2] / "examples" / "microgrid-rolling"
    if not source.exists():
        raise FileNotFoundError(f"找不到内置示例：{source}")
    dest = dest.resolve()
    if dest.exists() and any(dest.iterdir()) and not force:
        raise FileExistsError(f"目录非空：{dest}。使用 --force 覆盖。")
    if dest.exists() and force:
        shutil.rmtree(dest)
    shutil.copytree(source, dest)
    return dest
