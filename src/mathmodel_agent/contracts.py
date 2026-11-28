"""阶段交付物的机器可验证契约。

Agent 与 Skill 最大的区别之一：Skill 的「完成」靠模型自觉，
Agent 的「完成」由契约判定。这里的每个 check 都是可复现的。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from .config import AgentConfig
from .stages import get_stage

FIGURE_EXTS = {".pdf", ".png", ".svg", ".jpg", ".jpeg"}
PLACEHOLDER_RE = re.compile(r"\bTODO\b|\bTBD\b|\bXXX\b|待补充|待完善|占位符", re.I)
MANIFEST_NAME_RE = re.compile(r"(?:fig_[A-Za-z0-9][A-Za-z0-9_\-]*|tikz_[A-Za-z0-9][A-Za-z0-9_\-]*)")


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""
    level: str = "error"  # error | warn

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "ok": self.ok, "detail": self.detail, "level": self.level}


@dataclass
class ValidationResult:
    stage: str
    checks: list[Check] = field(default_factory=list)

    def add(self, name: str, ok: bool, detail: str = "", level: str = "error") -> None:
        self.checks.append(Check(name=name, ok=ok, detail=detail, level=level))

    @property
    def errors(self) -> list[Check]:
        return [c for c in self.checks if not c.ok and c.level == "error"]

    @property
    def warnings(self) -> list[Check]:
        return [c for c in self.checks if not c.ok and c.level == "warn"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "ok": self.ok,
            "checks": [c.to_dict() for c in self.checks],
            "errors": len(self.errors),
            "warnings": len(self.warnings),
        }

    def summary(self) -> str:
        lines = []
        for c in self.checks:
            mark = "✅" if c.ok else ("⚠️" if c.level == "warn" else "❌")
            lines.append(f"{mark} {c.name}" + (f" — {c.detail}" if c.detail else ""))
        return "\n".join(lines)


# ---------------------------------------------------------------- 基础工具


def _text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _chars(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _has_any(text: str, words: Iterable[str]) -> bool:
    return any(w in text for w in words)


def _find_first(root: Path, pattern: str) -> Path | None:
    matches = sorted(root.glob(pattern))
    return matches[0] if matches else None


@dataclass
class PdfInfo:
    pages: int
    width_pt: float | None
    height_pt: float | None
    error: str = ""

    @property
    def ratio(self) -> float | None:
        if not self.width_pt or not self.height_pt:
            return None
        return max(self.width_pt, self.height_pt) / min(self.width_pt, self.height_pt)


def pdf_info(path: Path) -> PdfInfo:
    """PDF 探测：优先用 pypdf（可读压缩对象流），否则退回轻量正则。"""
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(str(path))
        pages = len(reader.pages)
        width = height = None
        if pages:
            box = reader.pages[0].mediabox
            width, height = float(box.width), float(box.height)
        return PdfInfo(pages, width, height)
    except Exception:
        pass

    try:
        data = path.read_bytes()
    except OSError as exc:
        return PdfInfo(0, None, None, str(exc))
    if not data.startswith(b"%PDF"):
        return PdfInfo(0, None, None, "文件头不是 %PDF")
    pages = len(re.findall(rb"/Type\s*/Page(?![s])", data))
    box = re.search(
        rb"/MediaBox\s*\[\s*([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)\s+([\d.+-]+)", data
    )
    width = height = None
    if box:
        x0, y0, x1, y1 = (float(v) for v in box.groups())
        width, height = abs(x1 - x0), abs(y1 - y0)
    return PdfInfo(pages, width, height)


def _pdf_text(path: Path) -> str | None:
    """提取 PDF 文本：优先 PyMuPDF（对中文字体更稳），再试 pypdf。"""
    try:
        import fitz  # type: ignore

        with fitz.open(str(path)) as doc:
            return "\n".join(page.get_text() for page in doc)
    except Exception:
        pass
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(str(path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception:
        return None


def _manifest_data_entries(path: Path) -> tuple[list[str], list[str]]:
    """解析 FIGURE_MANIFEST：返回（数据图名单，其它名单）。"""
    text = _text(path)
    data: list[str] = []
    other: list[str] = []
    in_data = False
    for line in text.splitlines():
        stripped = line.strip()
        if re.match(r"^#{1,6}\s*数据图", stripped) or re.match(
            r"^\*\*.*数据图.*\*\*", stripped
        ):
            in_data = True
            continue
        if re.match(r"^#{1,6}\s", stripped) or re.match(r"^\*\*.+\*\*$", stripped):
            in_data = False
            continue
        for name in MANIFEST_NAME_RE.findall(line):
            if name.startswith("fig_") and in_data:
                if name not in data:
                    data.append(name)
            elif name not in other and name not in data:
                # 数据图章节里的 tikz_ 不算数据图
                other.append(name)
    return data, other


def _manifest_names_in_any(root: Path) -> list[str]:
    names: list[str] = []
    for path in [root / "analysis" / "FIGURE_MANIFEST.md", root / "analysis" / "PROBLEM_ANALYSIS.md"]:
        if path.exists():
            for name in MANIFEST_NAME_RE.findall(_text(path)):
                if name not in names:
                    names.append(name)
    return names


# ---------------------------------------------------------------- 各阶段契约


def _check_analyze(root: Path, res: ValidationResult, cfg: AgentConfig) -> None:
    doc = root / "analysis" / "PROBLEM_ANALYSIS.md"
    res.add("赛题分析报告存在", doc.exists(), str(doc.relative_to(root)))
    if not doc.exists():
        return
    text = _text(doc)
    n = _chars(text)
    res.add("分析报告篇幅 ≥ 1000 字", n >= 1000, f"当前 {n} 字")
    res.add("包含赛题概述", _has_any(text, ("赛题概述", "问题重述")), "需让读者不看原题也能理解背景")
    res.add("包含子问题拆解", _has_any(text, ("子问题拆解", "子问题", "问题拆解")), "每个子问题必须有输入/输出/约束")
    res.add("包含变量或符号说明", _has_any(text, ("变量定义", "符号说明", "变量与符号", "符号表")), "")
    res.add("包含建模思路", _has_any(text, ("建模思路", "模型路线", "求解思路")), "")

    manifest = root / "analysis" / "FIGURE_MANIFEST.md"
    has_block = manifest.exists() or "FIGURE_MANIFEST" in text
    res.add("图表预规划存在", has_block, "FIGURE_MANIFEST 供下游图表阶段对账")
    names = _manifest_names_in_any(root)
    res.add(
        "图表预规划 ≥ 3 张",
        len(names) >= 3,
        f"当前识别到 {len(names)} 张：{', '.join(names[:6])}",
        level="error",
    )


def _check_model(root: Path, res: ValidationResult, cfg: AgentConfig) -> None:
    doc = root / "modeling" / "MODELING_REPORT.md"
    res.add("建模报告存在", doc.exists(), str(doc.relative_to(root)))
    if not doc.exists():
        return
    text = _text(doc)
    n = _chars(text)
    res.add("建模报告篇幅 ≥ 1800 字", n >= 1800, f"当前 {n} 字")
    res.add("包含模型假设", _has_any(text, ("模型假设", "基本假设", "假设")), "")
    res.add("包含符号说明", _has_any(text, ("符号说明", "符号表", "变量说明")), "")
    res.add("包含模型公式", _has_any(text, ("\\begin{equation}", "\\[", "$$", "\\frac")), "至少一个目标函数或递推式")
    res.add("包含约束条件", _has_any(text, ("约束条件", "约束", "s.t.", "subject to")), "优化类必须写明约束")
    res.add("包含灵敏度/敏感性设计", _has_any(text, ("灵敏度", "敏感性", "sensitivity")), "")
    res.add("包含结果预期范围", _has_any(text, ("预期范围", "结果预期", "合理范围")), "没有预期就无法判断结果是否荒谬", level="warn")


def _check_code(root: Path, res: ValidationResult, cfg: AgentConfig) -> None:
    code_dir = root / "code"
    py_files = sorted(code_dir.rglob("*.py")) if code_dir.exists() else []
    res.add("存在 Python 实现", bool(py_files), f"{len(py_files)} 个 .py 文件")
    if py_files:
        bad = [p.name for p in py_files if "NotImplementedError" in _text(p)]
        res.add("没有未实现的占位代码", not bad, ", ".join(bad))

    results = root / "results" / "all_results.json"
    res.add("结果文件存在", results.exists(), str(results.relative_to(root)))
    if results.exists():
        try:
            data = json.loads(_text(results))
            nonempty = bool(data)
            res.add("结果 JSON 可解析且非空", nonempty, f"顶层类型 {type(data).__name__}")
            if isinstance(data, dict):
                res.add("结果覆盖至少 1 个子问题", len(data) >= 1, f"{len(data)} 个顶层键")
        except json.JSONDecodeError as exc:
            res.add("结果 JSON 可解析", False, f"JSON 错误：{exc}")

    if results.exists():
        # 只以入口脚本判断结果是否过期，辅助脚本（如 svg2pdf）不参与
        entry = code_dir / "main.py"
        candidates = [entry] if entry.exists() else py_files
        if candidates:
            newest = max(p.stat().st_mtime for p in candidates)
            if results.stat().st_mtime + 1 < newest:
                res.add("结果不早于代码", False, "入口脚本比结果新，结果可能已过期", level="warn")

    req = code_dir / "requirements.txt"
    res.add("声明依赖", req.exists(), "建议写 requirements.txt 以保证可复现", level="warn")


def _check_figures(root: Path, res: ValidationResult, cfg: AgentConfig) -> None:
    fig_dir = root / "figures"
    figs: list[Path] = []
    if fig_dir.exists():
        for p in fig_dir.rglob("*"):
            if p.is_file() and p.suffix.lower() in FIGURE_EXTS and MANIFEST_NAME_RE.match(p.stem):
                figs.append(p)
    res.add(
        f"数据图数量 ≥ {cfg.min_data_figures}",
        len(figs) >= cfg.min_data_figures,
        f"当前 {len(figs)} 张：" + ", ".join(p.name for p in figs[:6]),
    )
    small = [p.name for p in figs if p.stat().st_size < 1024]
    res.add("图片不是空文件（>1KB）", not small, ", ".join(small))

    manifest = root / "analysis" / "FIGURE_MANIFEST.md"
    if manifest.exists():
        required, _ = _manifest_data_entries(manifest)
        stems = {p.stem for p in figs}
        missing = [name for name in required if name not in stems]
        res.add(
            "manifest 中的数据图全部生成",
            not missing,
            "缺少：" + ", ".join(missing[:8]) if missing else f"计划 {len(required)} 张",
        )
    else:
        res.add("存在 FIGURE_MANIFEST", False, "无 manifest 时只做数量检查", level="warn")

    vectors = [p for p in figs if p.suffix.lower() == ".pdf"]
    res.add("优先输出矢量图", bool(vectors), "印刷级交付建议 PDF", level="warn")


def _check_paper(root: Path, res: ValidationResult, cfg: AgentConfig) -> None:
    main_tex = root / "paper" / "main.tex"
    res.add("论文主文件存在", main_tex.exists(), str(main_tex.relative_to(root)))
    if main_tex.exists():
        text = _text(main_tex)
        sections = sorted((root / "paper" / "sections").glob("*.tex"))
        joined = text + "\n" + "\n".join(_text(p) for p in sections)
        n = _chars(joined)
        res.add("论文正文 ≥ 3000 字", n >= 3000, f"当前 {n} 字（含章节文件）")
        res.add("使用 LaTeX 文档类", "\\documentclass" in text, "")
        res.add("包含摘要", _has_any(joined, ("\\begin{abstract}", "摘要")), "")

        sections = sorted((root / "paper" / "sections").glob("*.tex"))
        res.add("章节文件 ≥ 4 个", len(sections) >= 4, f"当前 {len(sections)} 个")
        if "\\cite" in joined and not _has_any(
            joined, ("\\bibliography", "\\begin{thebibliography}", "refs.bib")
        ):
            res.add("引用有对应文献表", False, "正文有 \\cite 但未发现参考文献表", level="warn")

        hits = sorted(set(PLACEHOLDER_RE.findall(joined)))
        res.add("没有 TODO/占位内容", not hits, ", ".join(hits))

        if "\\includegraphics" in joined:
            res.add("插图有引用命令", True, "已使用 \\includegraphics")

    pdf = root / "paper" / "main.pdf"
    res.add("论文 PDF 已生成", pdf.exists(), str(pdf.relative_to(root)))
    if pdf.exists():
        info = pdf_info(pdf)
        res.add("PDF 可解析", bool(info.pages), info.error or f"{info.pages} 页")
        if info.pages:
            res.add("论文页数 ≥ 4", info.pages >= 4, f"当前 {info.pages} 页")
            res.add("论文页数达到竞赛常见规模（≥8）", info.pages >= 8, f"当前 {info.pages} 页", level="warn")


def _check_poster(root: Path, res: ValidationResult, cfg: AgentConfig) -> None:
    pdf = root / "poster" / "poster.pdf"
    res.add("海报 PDF 存在", pdf.exists(), str(pdf.relative_to(root)))
    if not pdf.exists():
        return
    info = pdf_info(pdf)
    res.add("海报 PDF 可解析", bool(info.pages), info.error or "")
    if info.pages:
        res.add("海报为单页", info.pages == 1, f"当前 {info.pages} 页")
    ratio = info.ratio
    if ratio is not None:
        if info.width_pt and info.height_pt:
            res.add(
                "海报为竖版",
                info.height_pt > info.width_pt,
                f"{info.width_pt:.0f} × {info.height_pt:.0f} pt",
            )
        res.add("高宽比为 1:√2", abs(ratio - 1.4142) <= 0.03, f"当前 1:{ratio:.4f}")
        if info.width_pt and info.height_pt:
            short_mm = min(info.width_pt, info.height_pt) * 25.4 / 72
            res.add(
                "达到 A 系列印刷尺寸（短边 ≥ 420mm）",
                short_mm >= 420,
                f"短边约 {short_mm:.0f} mm（A3=297, A2=420, A1=594, A0=841）",
                level="warn",
            )
    else:
        res.add("可读取海报尺寸", False, "未找到 MediaBox，无法校验 A 系列比例", level="warn")

    text = _pdf_text(pdf)
    if text is None:
        res.add("校验团队信息", False, "PDF 文本提取器不可用，请人工确认", level="warn")
    elif not text.strip():
        res.add(
            "校验团队信息",
            False,
            "PDF 无文本层（可能已转曲），无法自动校验，请人工确认",
            level="warn",
        )
    else:
        names = [m.name for m in cfg.team if m.name]
        found = [name for name in names if name in text]
        res.add(
            "海报包含团队成员姓名",
            bool(found) if names else False,
            ("找到：" + "、".join(found)) if names else "配置中未填写团队成员",
            level="error" if names else "warn",
        )
        res.add("海报包含关键结果数字", bool(re.search(r"\d+\.\d+%|\d{4,}", text)), "", level="warn")

    speech = root / "poster" / "speech.md"
    res.add("提供讲解稿", speech.exists(), "建议附 60–120 秒讲稿", level="warn")


_CHECKERS = {
    "analyze": _check_analyze,
    "model": _check_model,
    "code": _check_code,
    "figures": _check_figures,
    "paper": _check_paper,
    "poster": _check_poster,
}


def validate(stage_key: str, project: Path, config: AgentConfig | None = None) -> ValidationResult:
    """运行指定阶段的全部契约检查。"""
    stage = get_stage(stage_key)
    cfg = config or AgentConfig.load(project)
    result = ValidationResult(stage=stage.key)
    _CHECKERS[stage.contract](project.resolve(), result, cfg)
    return result
