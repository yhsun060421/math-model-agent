"""Agent 的工具层：受限文件读写、Python 执行、LaTeX 编译与契约验收。"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import AgentConfig
from .contracts import validate as run_validation

MAX_READ = 120_000
MAX_WRITE = 2_000_000
MAX_OUTPUT = 30_000


class ToolError(RuntimeError):
    pass


def _schema(props: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": props,
        "required": list(props.keys()),
        "additionalProperties": False,
    }


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "name": "read_file",
        "description": "读取项目内的文本文件。路径必须是相对项目根目录的相对路径。目录会返回文件清单。",
        "input_schema": _schema(
            {
                "path": {"type": "string", "description": "相对路径，例如 analysis/PROBLEM_ANALYSIS.md"},
                "max_chars": {"type": "integer", "description": "最多返回多少字符，默认 20000"},
            }
        ),
        "strict": True,
    },
    {
        "name": "write_file",
        "description": "写入或覆盖项目内的文本文件（自动创建父目录）。禁止写到项目外。",
        "input_schema": _schema(
            {
                "path": {"type": "string", "description": "相对路径"},
                "content": {"type": "string", "description": "完整文件内容"},
            }
        ),
        "strict": True,
    },
    {
        "name": "list_files",
        "description": "列出项目内匹配 glob 的文件，最多 200 条。",
        "input_schema": _schema(
            {
                "pattern": {"type": "string", "description": "glob，例如 figures/* 或 **/*.py"},
            }
        ),
        "strict": True,
    },
    {
        "name": "run_python",
        "description": "用当前 Python 解释器执行项目内某个 .py 脚本，返回退出码与截断后的 stdout/stderr。",
        "input_schema": _schema(
            {
                "script": {"type": "string", "description": "相对路径，例如 code/main.py"},
                "args": {"type": "string", "description": "命令行参数；没有就填空字符串"},
            }
        ),
        "strict": True,
    },
    {
        "name": "compile_latex",
        "description": "编译项目内的 LaTeX 文件，生成同目录 PDF。engine 可选 xelatex/pdflatex/latexmk。",
        "input_schema": _schema(
            {
                "tex_path": {"type": "string", "description": "相对路径，例如 paper/main.tex"},
                "engine": {"type": "string", "description": "xelatex、pdflatex 或 latexmk"},
            }
        ),
        "strict": True,
    },
    {
        "name": "validate_stage",
        "description": "运行当前阶段的机器契约检查，返回逐项 ✅/❌。有 error 时不要结束阶段。",
        "input_schema": _schema({}),
        "strict": True,
    },
    {
        "name": "finish_stage",
        "description": "声明本阶段完成。会再次运行契约检查；只有全部通过才会真正结束并交给人工确认。",
        "input_schema": _schema(
            {
                "summary": {
                    "type": "string",
                    "description": "做了什么、关键数字、遗留风险；不要超过 500 字",
                }
            }
        ),
        "strict": True,
    },
]


@dataclass
class ToolBox:
    root: Path
    stage_key: str
    config: AgentConfig
    finished: bool = False
    finish_summary: str = ""
    last_validation: dict[str, Any] | None = None
    calls: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.root = self.root.resolve()

    # ------------------------------------------------------------ 安全路径

    def _resolve(self, rel: str) -> Path:
        rel = (rel or "").strip().replace("\\", "/")
        if not rel:
            raise ToolError("路径不能为空")
        if rel.startswith("/") or (len(rel) > 1 and rel[1] == ":"):
            raise ToolError("只接受相对项目根目录的路径")
        candidate = (self.root / rel).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise ToolError(f"路径越界：{rel}")
        return candidate

    # ------------------------------------------------------------ 工具实现

    def read_file(self, path: str, max_chars: int = 20000) -> str:
        target = self._resolve(path)
        if not target.exists():
            raise ToolError(f"文件不存在：{path}")
        if target.is_dir():
            files = sorted(p for p in target.rglob("*") if p.is_file())[:100]
            return "\n".join(f"{p.relative_to(self.root).as_posix()}  {p.stat().st_size} B" for p in files)
        limit = max(1000, min(int(max_chars), MAX_READ))
        text = target.read_text(encoding="utf-8", errors="ignore")
        if len(text) > limit:
            return text[:limit] + f"\n\n[... 截断：共 {len(text)} 字，只返回前 {limit} 字 ...]"
        return text

    def write_file(self, path: str, content: str) -> str:
        target = self._resolve(path)
        if len(content) > MAX_WRITE:
            raise ToolError(f"内容过大：{len(content)} 字（上限 {MAX_WRITE}）")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return f"已写入 {target.relative_to(self.root)}（{len(content)} 字）"

    def list_files(self, pattern: str = "**/*") -> str:
        pattern = (pattern or "**/*").replace("\\", "/")
        if pattern.startswith("/") or ".." in Path(pattern).parts:
            raise ToolError("glob 不能越出项目目录")
        files = [p for p in self.root.glob(pattern) if p.is_file()]
        files.sort(key=lambda p: str(p))
        if not files:
            return "（没有匹配的文件）"
        shown = files[:200]
        lines = [f"{p.relative_to(self.root).as_posix()}  {p.stat().st_size} B" for p in shown]
        if len(files) > len(shown):
            lines.append(f"... 共 {len(files)} 个文件，只显示前 {len(shown)} 个")
        return "\n".join(lines)

    def run_python(self, script: str, args: str = "") -> str:
        target = self._resolve(script)
        if not target.exists() or target.suffix != ".py":
            raise ToolError(f"不是可执行的 .py 文件：{script}")
        cmd = [sys.executable or self.config.python_executable, str(target)]
        if args.strip():
            cmd.extend(shlex.split(args))
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["MPLBACKEND"] = "Agg"
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(self.root),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="ignore",
                timeout=self.config.command_timeout_sec,
                env=env,
            )
        except subprocess.TimeoutExpired:
            raise ToolError(f"运行超时（>{self.config.command_timeout_sec}s）：{script}")
        out = (proc.stdout or "") + ("\n[stderr]\n" + proc.stderr if proc.stderr else "")
        return f"exit_code={proc.returncode}\n" + out[:MAX_OUTPUT]

    def compile_latex(self, tex_path: str, engine: str = "") -> str:
        target = self._resolve(tex_path)
        if not target.exists() or target.suffix != ".tex":
            raise ToolError(f"不是 .tex 文件：{tex_path}")
        engine = (engine or self.config.latex_engine or "xelatex").lower()
        if engine not in {"xelatex", "pdflatex", "latexmk"}:
            raise ToolError("engine 只能是 xelatex、pdflatex 或 latexmk")
        cwd = target.parent
        if engine == "latexmk":
            cmd = ["latexmk", f"-{self.config.latex_engine}", "-interaction=nonstopmode", "-halt-on-error", target.name]
        else:
            cmd = [engine, "-interaction=nonstopmode", "-halt-on-error", target.name]
        logs = []
        for _ in range(1 if engine == "latexmk" else 2):
            try:
                proc = subprocess.run(
                    cmd,
                    cwd=str(cwd),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    timeout=self.config.command_timeout_sec,
                )
            except FileNotFoundError:
                raise ToolError(f"未找到 LaTeX 引擎：{engine}。请安装 TeX Live / MiKTeX。")
            except subprocess.TimeoutExpired:
                raise ToolError(f"LaTeX 编译超时（>{self.config.command_timeout_sec}s）")
            logs.append((proc.stdout or "")[-12000:] + (proc.stderr or "")[-4000:])
            if proc.returncode != 0:
                return f"exit_code={proc.returncode}\n" + "\n".join(logs)[-MAX_OUTPUT:]
        pdf = target.with_suffix(".pdf")
        if not pdf.exists():
            return "exit_code=0 但没有生成 PDF\n" + "\n".join(logs)[-MAX_OUTPUT:]
        return f"编译成功：{pdf.relative_to(self.root)}（{pdf.stat().st_size} B）\n" + "\n".join(logs)[-8000:]

    def validate_stage(self) -> str:
        result = run_validation(self.stage_key, self.root, self.config)
        self.last_validation = result.to_dict()
        head = "契约通过 ✅" if result.ok else f"契约未通过：{len(result.errors)} 个 error"
        return head + "\n" + result.summary()

    def finish_stage(self, summary: str) -> str:
        result = run_validation(self.stage_key, self.root, self.config)
        self.last_validation = result.to_dict()
        if not result.ok:
            return (
                "拒绝结束：仍有契约 error。请修复后重试。\n"
                + result.summary()
            )
        self.finished = True
        self.finish_summary = summary.strip()[:500]
        return "阶段完成，已交给人工确认。"

    # ------------------------------------------------------------ 调度

    def execute(self, name: str, args: dict[str, Any]) -> tuple[str, bool]:
        self.calls.append(name)
        try:
            if name == "read_file":
                return self.read_file(args["path"], int(args.get("max_chars", 20000))), False
            if name == "write_file":
                return self.write_file(args["path"], args["content"]), False
            if name == "list_files":
                return self.list_files(args.get("pattern", "**/*")), False
            if name == "run_python":
                return self.run_python(args["script"], args.get("args", "")), False
            if name == "compile_latex":
                return self.compile_latex(args["tex_path"], args.get("engine", "")), False
            if name == "validate_stage":
                return self.validate_stage(), False
            if name == "finish_stage":
                text = self.finish_stage(args["summary"])
                return text, not self.finished
            raise ToolError(f"未知工具：{name}")
        except ToolError as exc:
            return f"工具错误：{exc}", True
        except KeyError as exc:
            return f"缺少参数：{exc}", True
        except Exception as exc:  # 工具不应把 Agent 打崩
            return f"工具异常：{type(exc).__name__}: {exc}", True

    def usage_summary(self) -> str:
        if not self.calls:
            return "（未调用工具）"
        counts: dict[str, int] = {}
        for name in self.calls:
            counts[name] = counts.get(name, 0) + 1
        return ", ".join(f"{k}×{v}" for k, v in counts.items())
