"""可持久化的运行状态：阶段、门禁、反馈与事件流。"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .stages import STAGES, STAGE_BY_KEY, get_stage, next_stage

STATE_DIR = ".mathmodel"
STATUSES = {"pending", "running", "awaiting_gate", "approved", "rejected", "blocked"}


class StateError(RuntimeError):
    """状态机非法操作。"""


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _slug(text: str) -> str:
    text = re.sub(r"[^\w一-鿿-]+", "-", text.strip())
    return text.strip("-") or "project"


class RunState:
    def __init__(self, project: Path, data: dict[str, Any]):
        self.project = project.resolve()
        self.data = data

    # ------------------------------------------------------------ 持久化

    @classmethod
    def create(cls, project: Path, name: str) -> "RunState":
        stages = {
            s.key: {
                "status": "pending",
                "attempts": 0,
                "started_at": None,
                "finished_at": None,
                "summary": "",
                "gate": None,
                "validation": None,
            }
            for s in STAGES
        }
        data = {
            "schema": 1,
            "project": name,
            "created_at": now_iso(),
            "updated_at": now_iso(),
            "current_stage": STAGES[0].key,
            "status": "active",
            "last_error": None,
            "stages": stages,
        }
        state = cls(project, data)
        state.save()
        state.log("init", None, f"项目初始化：{name}")
        return state

    @classmethod
    def load(cls, project: Path) -> "RunState":
        path = project.resolve() / STATE_DIR / "state.json"
        if not path.exists():
            raise StateError(f"未找到运行状态：{path}。请先执行 mathmodel init。")
        return cls(project, json.loads(path.read_text(encoding="utf-8")))

    def save(self) -> None:
        self.data["updated_at"] = now_iso()
        directory = self.project / STATE_DIR
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "state.json"
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)

    def log(self, event: str, stage: str | None, detail: str = "") -> None:
        directory = self.project / STATE_DIR
        directory.mkdir(parents=True, exist_ok=True)
        entry = {"at": now_iso(), "event": event, "stage": stage, "detail": detail}
        with (directory / "events.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def events(self) -> list[dict[str, Any]]:
        path = self.project / STATE_DIR / "events.jsonl"
        if not path.exists():
            return []
        out = []
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue
        return out

    # ------------------------------------------------------------ 查询

    @property
    def current_key(self) -> str:
        return self.data["current_stage"]

    @property
    def current(self) -> dict[str, Any]:
        return self.data["stages"][self.current_key]

    def stage(self, key: str) -> dict[str, Any]:
        if key not in self.data["stages"]:
            raise StateError(f"未知阶段：{key}")
        return self.data["stages"][key]

    def can_run(self, key: str) -> tuple[bool, str]:
        st = self.stage(key)
        if self.data["status"] == "completed":
            return False, "项目已完成全部阶段"
        if st["status"] == "running":
            return False, "该阶段正在运行"
        if st["status"] == "awaiting_gate":
            return False, "该阶段等待人工确认，请先执行 gate approve/revise"
        if st["status"] == "approved":
            return False, "该阶段已通过，不能重复运行"
        if st["status"] == "rejected":
            return False, "该阶段已被否决，请使用 --retry 重新运行"
        if st["status"] == "blocked":
            return False, "该阶段被阻塞，请先处理阻塞原因，再用 --retry 重跑"
        return True, ""

    # ------------------------------------------------------------ 状态迁移

    def mark_running(self, key: str) -> None:
        st = self.stage(key)
        st["status"] = "running"
        st["attempts"] = int(st.get("attempts") or 0) + 1
        st["started_at"] = now_iso()
        st["finished_at"] = None
        self.data["current_stage"] = key
        self.data["status"] = "active"
        self.data["last_error"] = None
        self.save()
        self.log("stage_start", key, f"第 {st['attempts']} 次尝试")

    def mark_awaiting_gate(self, key: str, validation: dict[str, Any], summary: str = "") -> None:
        st = self.stage(key)
        st["status"] = "awaiting_gate"
        st["finished_at"] = now_iso()
        st["validation"] = validation
        st["summary"] = summary
        self.save()
        self.log("stage_awaiting_gate", key, summary or "交付物通过契约检查")

    def mark_failed(self, key: str, error: str) -> None:
        st = self.stage(key)
        st["status"] = "pending"
        st["finished_at"] = now_iso()
        self.data["last_error"] = error
        self.save()
        self.log("stage_failed", key, error)

    def gate(self, decision: str, note: str = "") -> str:
        """对当前等待确认的阶段做人工裁决。"""
        key = self.current_key
        st = self.stage(key)
        if st["status"] != "awaiting_gate":
            raise StateError(
                f"阶段 {key} 当前状态为 {st['status']}，只有 awaiting_gate 才能裁决"
            )
        decision = decision.lower()
        if decision not in {"approve", "revise", "reject"}:
            raise StateError("裁决只能是 approve / revise / reject")

        st["gate"] = {"decision": decision, "note": note, "at": now_iso()}
        self.log(f"gate_{decision}", key, note)

        if decision == "approve":
            st["status"] = "approved"
            nxt = next_stage(key)
            if nxt is None:
                self.data["status"] = "completed"
                self.data["current_stage"] = key
                self.save()
                self.log("project_completed", key, "全部六段完成")
                return f"✅ 最后一段「{get_stage(key).title}」已通过，项目完成。"
            self.stage(nxt.key)["status"] = "pending"
            self.data["current_stage"] = nxt.key
            self.save()
            return f"✅ 已批准「{get_stage(key).title}」。下一段：{nxt.index}. {nxt.title}"

        if decision == "revise":
            st["status"] = "pending"
            st["summary"] = ""
            self.save()
            return f"🔄 已退回「{get_stage(key).title}」修改。反馈：{note or '（未填写）'}"

        st["status"] = "rejected"
        self.save()
        return f"⛔ 已否决「{get_stage(key).title}」。需 --retry 重新运行。反馈：{note or '（未填写）'}"

    def force_retry(self, key: str) -> None:
        st = self.stage(key)
        if st["status"] not in {"rejected", "blocked"}:
            raise StateError("只有 rejected/blocked 状态需要 --retry")
        st["status"] = "pending"
        self.save()
        self.log("stage_retry", key, "人工触发重跑")

    def set_blocked(self, key: str, reason: str) -> None:
        st = self.stage(key)
        st["status"] = "blocked"
        st["summary"] = reason
        self.save()
        self.log("stage_blocked", key, reason)

    # ------------------------------------------------------------ 展示

    def as_dict(self) -> dict[str, Any]:
        return self.data

    def table(self) -> str:
        icons = {
            "pending": "○",
            "running": "◐",
            "awaiting_gate": "◉",
            "approved": "●",
            "rejected": "✕",
            "blocked": "■",
        }
        rows = ["阶段                状态        尝试  交付物检查"]
        for s in STAGES:
            st = self.data["stages"][s.key]
            val = st.get("validation") or {}
            v = "通过" if val.get("ok") else (f"{val.get('errors', 0)} 项未过" if val else "—")
            rows.append(
                f"{s.index}. {s.title:<10} {icons.get(st['status'], '?')} {st['status']:<12} "
                f"{st.get('attempts', 0):>2}    {v}"
            )
        return "\n".join(rows)


def resolve_stage(key: str | None, state: RunState | None) -> str:
    if key:
        if key not in STAGE_BY_KEY:
            raise StateError(f"未知阶段：{key}")
        return key
    if state is None:
        raise StateError("缺少阶段信息")
    return state.current_key
