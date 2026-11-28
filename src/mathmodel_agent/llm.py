"""Claude 驱动的阶段执行循环（tool use + 契约验收 + 人工门禁）。"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .config import AgentConfig
from .prompts import build_system_prompt, build_user_prompt
from .stages import Stage
from .state import RunState
from .tools import TOOL_SCHEMAS, ToolBox

EventFn = Callable[[str, str], None]


@dataclass
class StageRun:
    ok: bool
    summary: str
    iterations: int
    usage: dict[str, int] = field(default_factory=dict)
    tool_calls: str = ""
    transcript: str = ""


def _noop(kind: str, text: str) -> None:
    return None


def _usage_add(total: dict[str, int], usage: Any) -> None:
    for key in (
        "input_tokens",
        "output_tokens",
        "cache_creation_input_tokens",
        "cache_read_input_tokens",
    ):
        value = getattr(usage, key, 0) or 0
        total[key] = total.get(key, 0) + int(value)


def run_stage(
    project: Path,
    stage: Stage,
    state: RunState,
    config: AgentConfig,
    on_event: EventFn | None = None,
) -> StageRun:
    """执行一个阶段，直到 finish_stage 或达到迭代上限。"""
    emit = on_event or _noop
    try:
        import anthropic
    except ImportError as exc:  # pragma: no cover - 依赖缺失路径
        raise RuntimeError(
            "未安装 anthropic。请执行：pip install 'mathmodel-agent[llm]'"
        ) from exc

    client = anthropic.Anthropic()
    toolbox = ToolBox(root=project, stage_key=stage.key, config=config)

    system = [
        {
            "type": "text",
            "text": build_system_prompt(project, stage, config),
            "cache_control": {"type": "ephemeral"},
        }
    ]
    messages: list[dict[str, Any]] = [
        {"role": "user", "content": build_user_prompt(project, stage, state, config)}
    ]

    usage_total: dict[str, int] = {}
    nudges = 0
    final_text = ""

    for iteration in range(1, config.max_iterations + 1):
        emit("iteration", f"第 {iteration}/{config.max_iterations} 轮 · {stage.title}")
        try:
            with client.messages.stream(
                model=config.model,
                max_tokens=config.max_tokens,
                system=system,  # type: ignore[arg-type]
                messages=messages,  # type: ignore[arg-type]
                tools=TOOL_SCHEMAS,  # type: ignore[arg-type]
                thinking={"type": "adaptive"},
                output_config={"effort": config.effort},
            ) as stream:
                response = stream.get_final_message()
        except anthropic.AuthenticationError as exc:
            raise RuntimeError(
                "Claude 认证失败：请设置 ANTHROPIC_API_KEY，或先执行 `ant auth login`。"
            ) from exc
        except anthropic.RateLimitError as exc:
            retry = exc.response.headers.get("retry-after", "60") if exc.response else "60"
            raise RuntimeError(f"触发限流，请在 {retry} 秒后重试。") from exc
        except anthropic.APIStatusError as exc:
            raise RuntimeError(f"Claude API 错误（{exc.status_code}）：{exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise RuntimeError("无法连接 Claude API，请检查网络或代理设置。") from exc

        _usage_add(usage_total, response.usage)
        if response.stop_reason == "refusal":
            detail = getattr(response.stop_details, "explanation", "") if response.stop_details else ""
            raise RuntimeError(f"模型拒绝了本次请求。{detail}".strip())
        if response.stop_reason == "max_tokens":
            raise RuntimeError(
                "输出达到 max_tokens 上限。请调大 mathmodel.json 中的 max_tokens 后重试。"
            )

        messages.append({"role": "assistant", "content": response.content})

        text_parts = [b.text for b in response.content if getattr(b, "type", "") == "text"]
        if text_parts:
            final_text = "\n".join(text_parts).strip()
            if final_text:
                emit("text", final_text[:1200])

        tool_uses = [b for b in response.content if getattr(b, "type", "") == "tool_use"]
        if not tool_uses:
            if toolbox.finished:
                break
            if nudges >= 2:
                raise RuntimeError(
                    "模型连续未调用工具，阶段未完成。请检查提示词或手动运行 validate。"
                )
            nudges += 1
            messages.append(
                {
                    "role": "user",
                    "content": "请继续本阶段：使用 write_file/run_python/compile_latex 完成交付物，"
                    "然后调用 validate_stage 与 finish_stage。不要只用文字描述。",
                }
            )
            continue

        results = []
        for block in tool_uses:
            emit("tool", f"{block.name} {json.dumps(block.input, ensure_ascii=False)[:300]}")
            output, is_error = toolbox.execute(block.name, dict(block.input))
            results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": output[:30000],
                    "is_error": is_error,
                }
            )
        messages.append({"role": "user", "content": results})

        if toolbox.finished:
            break
    else:
        raise RuntimeError(
            f"达到最大迭代次数 {config.max_iterations}，阶段仍未完成。"
            "请检查日志或调大 max_iterations。"
        )

    if not toolbox.finished:
        raise RuntimeError("阶段结束但未调用 finish_stage。请重试或检查契约。")

    transcript = _save_transcript(project, stage, messages, usage_total, toolbox)
    emit(
        "usage",
        "tokens: in={input_tokens} out={output_tokens} cache_read={cache_read_input_tokens}".format(
            **{k: usage_total.get(k, 0) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens")}
        ),
    )
    return StageRun(
        ok=True,
        summary=toolbox.finish_summary,
        iterations=iteration,
        usage=usage_total,
        tool_calls=toolbox.usage_summary(),
        transcript=str(transcript),
    )


def _save_transcript(
    project: Path,
    stage: Stage,
    messages: list[dict[str, Any]],
    usage: dict[str, int],
    toolbox: ToolBox,
) -> Path:
    directory = project / ".mathmodel" / "transcripts"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{stage.index:02d}-{stage.key}-{int(time.time())}.json"
    serializable = []
    for message in messages:
        content = message.get("content")
        if isinstance(content, list):
            content = [
                block.model_dump() if hasattr(block, "model_dump") else block
                for block in content
            ]
        serializable.append({"role": message["role"], "content": content})

    path.write_text(
        json.dumps(
            {
                "stage": stage.key,
                "model": None,
                "usage": usage,
                "tool_calls": toolbox.usage_summary(),
                "validation": toolbox.last_validation,
                "messages": serializable,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return path
