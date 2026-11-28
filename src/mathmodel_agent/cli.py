"""命令行入口：mathmodel init / run / status / gate / validate / report / skills / demo。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .config import TeamMember
from .orchestrator import demo, gate, init_project, load, report, run, status, validate
from .skills import inventory
from .stages import STAGES


def _team(text: str | None) -> list[TeamMember]:
    if not text:
        return []
    members = []
    for chunk in text.replace("，", ",").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        parts = [p.strip() for p in chunk.replace("/", ":").split(":")]
        members.append(
            TeamMember(
                name=parts[0],
                student_id=parts[1] if len(parts) > 1 else "",
                role=parts[2] if len(parts) > 2 else "",
            )
        )
    return members


def _print_event(kind: str, text: str) -> None:
    prefix = {
        "iteration": "▶",
        "tool": "🔧",
        "text": "💬",
        "usage": "📊",
    }.get(kind, "·")
    print(f"{prefix} {text}", flush=True)


def cmd_init(args: argparse.Namespace) -> int:
    dest = Path(args.directory)
    problem = Path(args.problem) if args.problem else None
    if problem and not problem.exists():
        print(f"❌ 找不到赛题文件：{problem}", file=sys.stderr)
        return 1
    try:
        init_project(
            dest,
            problem,
            name=args.name,
            competition=args.competition,
            team=_team(args.team),
            force=args.force,
        )
    except (FileExistsError, OSError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    print(f"✅ 已初始化：{dest.resolve()}")
    if not problem:
        print("⚠️ 未提供 --problem，请把赛题原文写入 problem.md。")
    print("下一步：mathmodel run " + str(dest) + " --offline   # 先生成阶段简报")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    project = Path(args.project)
    try:
        result = run(
            project,
            stage_key=args.stage,
            offline=args.offline,
            retry=args.retry,
            on_event=_print_event,
        )
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    if isinstance(result, Path):
        print(f"✅ 阶段简报已生成：{result}")
        print("把它交给任意具备文件/终端能力的 Agent，或执行 mathmodel run 调用内置 Claude 循环。")
        return 0
    print("\n✅ 阶段完成，等待人工确认。")
    print(f"   迭代：{result.iterations} 轮 · 工具：{result.tool_calls}")
    print(f"   摘要：{result.summary}")
    print(f"   记录：{result.transcript}")
    print("\n请审查交付物后执行：")
    print("   mathmodel gate approve --note '确认通过'")
    print("   mathmodel gate revise  --note '需要修改的地方'")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    try:
        info = status(Path(args.project))
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0
    print(f"\n📦 {info['project']}  ·  {info['competition']}  ·  {info['team']}")
    print(f"总状态：{info['status']}\n")
    print(info["table"])
    print(f"\n当前：{info['current_stage']['index']}. {info['current_stage']['title']} "
          f"（{info['current_stage']['status']}）")
    if info["current_stage"].get("summary"):
        print(f"摘要：{info['current_stage']['summary']}")
    print(f"\n下一步：{info['next_action']}")
    return 0


def cmd_gate(args: argparse.Namespace) -> int:
    try:
        message = gate(Path(args.project), args.decision, args.note or "")
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    print(message)
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    try:
        result = validate(Path(args.project), args.stage)
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(result["summary"])
        print(f"\n结果：{'✅ 通过' if result['ok'] else '❌ 未通过'}"
              f"（{result['errors']} error / {result['warnings']} warn）")
    return 0 if result["ok"] else 1


def cmd_report(args: argparse.Namespace) -> int:
    try:
        path = report(Path(args.project))
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    print(f"✅ 报告已生成：{path}")
    return 0


def cmd_skills(args: argparse.Namespace) -> int:
    print("\n已接入的 Skill（实际使用的 7 个）：\n")
    print(f"{'Skill':<24}{'字符数':>10}  用于阶段")
    print("-" * 72)
    for row in inventory():
        print(f"{row['name']:<24}{row['chars']:>10,}  {row['stages']}")
    print("\n完整流水线：")
    for s in STAGES:
        print(f"  {s.index}. {s.title:<8} ← {s.skill_label}")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    dest = Path(args.directory)
    try:
        project = demo(dest, force=args.force)
    except Exception as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    print(f"✅ 示例项目已复制到：{project}")
    print("\n逐阶段验收：")
    failed = 0
    for s in STAGES:
        result = validate(project, s.key)
        mark = "✅" if result["ok"] else "❌"
        print(f"  {mark} {s.index}. {s.title:<8} "
              f"（{result['errors']} error / {result['warnings']} warn）")
        failed += 0 if result["ok"] else 1
    path = report(project)
    print(f"\n报告：{path}")
    print("查看状态：mathmodel status " + str(project))
    return 0 if failed == 0 else 1


def cmd_version(args: argparse.Namespace) -> int:
    print(f"MathModel Copilot {__version__}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mathmodel",
        description="MathModel Copilot —— 可审计的人机协同数学建模智能体",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="初始化一个建模项目")
    p.add_argument("directory", help="项目目录")
    p.add_argument("--problem", help="赛题原文文件（md/txt）")
    p.add_argument("--name", help="项目名称")
    p.add_argument("--competition", default="custom",
                   help="cumcm/mcm/huawei/mathorcup/stats/custom")
    p.add_argument("--team", help="团队成员，格式 姓名:学号:角色,姓名:学号:角色")
    p.add_argument("--force", action="store_true", help="覆盖非空目录")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("run", help="运行当前阶段（或指定阶段）")
    p.add_argument("project", nargs="?", default=".", help="项目目录，默认当前目录")
    p.add_argument("--stage", help="指定阶段 key（默认当前阶段）")
    p.add_argument("--offline", action="store_true", help="不调用模型，只生成阶段简报")
    p.add_argument("--retry", action="store_true", help="重跑被否决/阻塞的阶段")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("status", help="查看流水线状态")
    p.add_argument("project", nargs="?", default=".", help="项目目录")
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("gate", help="对当前阶段做人工裁决")
    p.add_argument("decision", choices=["approve", "revise", "reject"], help="裁决")
    p.add_argument("--note", help="反馈说明")
    p.add_argument("project", nargs="?", default=".", help="项目目录")
    p.set_defaults(func=cmd_gate)

    p = sub.add_parser("validate", help="运行阶段契约检查")
    p.add_argument("project", nargs="?", default=".", help="项目目录")
    p.add_argument("--stage", help="指定阶段 key")
    p.add_argument("--json", action="store_true", help="输出 JSON")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("report", help="生成 RUN_REPORT.md")
    p.add_argument("project", nargs="?", default=".", help="项目目录")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("skills", help="列出已接入的 Skill")
    p.set_defaults(func=cmd_skills)

    p = sub.add_parser("demo", help="复制内置示例并逐阶段验收")
    p.add_argument("directory", nargs="?", default="mathmodel-demo", help="目标目录")
    p.add_argument("--force", action="store_true", help="覆盖非空目录")
    p.set_defaults(func=cmd_demo)

    p = sub.add_parser("version", help="显示版本")
    p.set_defaults(func=cmd_version)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    # Windows 控制台默认 GBK，统一改成 UTF-8，避免中文乱码
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
