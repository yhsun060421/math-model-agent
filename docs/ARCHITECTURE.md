# 架构

本文说明 MathModel Copilot 的运行原理、状态机、工具边界与扩展方式。

## 1. 设计目标

1. **可执行**：每个阶段都能在项目目录里产生真实交付物，而不是聊天记录。
2. **可验收**：完成由契约判定，模型不能自证完成。
3. **可干预**：人可以在每个阶段审查、退回、否决。
4. **可追溯**：状态、事件、模型输出、token 用量都落盘。
5. **可离线**：没有 API Key 也能生成阶段简报，交给任意 Agent 执行。
6. **低依赖**：核心只用 Python 标准库；Claude 与 PDF 文本提取均为可选依赖。

## 2. 组件

```text
CLI (cli.py)
  │
  ├── init ──────── scaffold: 目录 / mathmodel.json / state.json
  ├── run ───────── orchestrator.run
  │                   ├── offline → prompts.stage_brief → .mathmodel/briefs/
  │                   └── online  → llm.run_stage
  │                                   ├── prompts.build_system_prompt
  │                                   ├── prompts.build_user_prompt
  │                                   ├── tools.ToolBox
  │                                   └── contracts.validate
  ├── gate ──────── state.RunState.gate
  ├── validate ──── contracts.validate
  ├── report ────── report → RUN_REPORT.md
  └── demo ──────── examples/microgrid-rolling → 逐段验收
```

| 模块 | 职责 | 关键约束 |
|---|---|---|
| `stages.py` | 六段规格：目标、输入、输出、契约名、门禁问题 | 只描述，不执行 |
| `contracts.py` | 每段的机器检查 | 纯函数，不改项目 |
| `state.py` | 状态机与事件流 | 原子写，非法迁移抛 `StateError` |
| `tools.py` | 文件、Python、LaTeX | 路径必须落在项目根内 |
| `prompts.py` | 系统提示 + 阶段提示 + 上游摘要 | Skill 渐进加载 |
| `llm.py` | Claude tool-use 循环 | 直到 `finish_stage` 才返回 |
| `orchestrator.py` | 组合以上模块 | 运行失败必须落状态 |
| `report.py` | 生成人类可读报告 | 只读状态与文件 |

## 3. 状态机

### 3.1 状态

| 状态 | 含义 | 可执行操作 |
|---|---|---|
| `pending` | 待执行 | `run`（或 `run --offline`） |
| `running` | 正在执行 | 等待；中断后 `run --retry` |
| `awaiting_gate` | 契约通过，等待人 | `gate approve/revise/reject` |
| `approved` | 人已批准 | 无（下一段自动变 pending） |
| `rejected` | 人被否决 | `run --retry` |
| `blocked` | 外部原因阻塞 | 人工处理后 `run --retry` |

### 3.2 迁移

```text
pending --run--> running
running --契约通过--> awaiting_gate
running --异常/契约失败--> pending（记录 last_error）
awaiting_gate --approve--> approved（并推进下一段）
awaiting_gate --revise--> pending（反馈进入下一轮提示词）
awaiting_gate --reject--> rejected
rejected --run --retry--> pending
approved（最后一段）--> 项目 completed
```

**唯一能推进阶段的入口是 `gate approve`**，它是 CLI 命令，模型工具集中没有这个能力。
这是「人机协同」在权限层的硬约束。

### 3.3 持久化

```text
.mathmodel/
├── state.json        # 阶段状态、尝试次数、门禁、最近一次校验
├── events.jsonl      # 追加式事件流
├── briefs/           # 离线阶段简报
└── transcripts/      # 每次模型运行的完整消息与用量
```

`state.json` 通过临时文件 + `os.replace` 原子写入，避免中断导致半写状态。

## 4. 工具层与安全边界

工具是模型唯一能改变项目的方式。当前提供：

| 工具 | 能力 | 安全措施 |
|---|---|---|
| `read_file` | 读文本/列目录 | 限 120K 字符；路径 resolve 后必须在根内 |
| `write_file` | 写文本 | 拒绝绝对路径与 `..`；限 2MB |
| `list_files` | glob 列文件 | 拒绝越界 glob；最多 200 条 |
| `run_python` | 跑项目内 `.py` | `subprocess` 无 shell；超时；工作目录固定 |
| `compile_latex` | 编译 `.tex` | 引擎白名单；超时；必须真的产出 PDF |
| `validate_stage` | 跑契约 | 只读 |
| `finish_stage` | 声明完成 | 内部再跑契约，error 即拒绝 |

**没有开放任意 shell。** 模型不能执行 `rm`、`git`、`curl` 等命令。
这不是为了限制能力，而是为了让「模型能做什么」可审计。

路径检查：

```python
candidate = (root / rel).resolve()
if candidate != root and root not in candidate.parents:
    raise ToolError("路径越界")
```

符号链接会先 resolve，因此指向项目外的链接同样被拒绝。

## 5. 提示词装配

### 5.1 系统提示

由三部分组成：

1. `SYSTEM_CORE`：角色、六条不可违反原则、工具纪律、流水线；
2. 项目信息：名称、赛项、团队、当前阶段目标、交付物、完成定义、门禁问题；
3. `STAGE_METHOD[stage]`：该阶段的具体工作方法；
4. 该阶段对应 Skill 的原文（可截断，带预算）。

系统提示带 `cache_control: ephemeral`。由于 Skill 文本在同一阶段的多轮工具调用中不变，
缓存可以显著降低重复输入成本。

### 5.2 用户提示

- 赛题原文（最多 12K 字符）；
- 上游交付物摘要（每个最多 6K 字符）；
- 上一轮人工反馈（`gate revise` 的 note）；
- 上次失败原因与契约未过项；
- 执行要求（先列计划、再写文件、validate、finish）。

### 5.3 渐进加载

`skills.py` 只加载当前阶段引用的 Skill，并按 `skill_char_budget` 分配预算。
赛题分析阶段不会加载论文写作手册，论文阶段也不会加载赛题分析手册。

## 6. 模型循环

`llm.run_stage` 的伪代码：

```text
messages = [user: 阶段任务]
for i in range(max_iterations):
    response = stream(model, system, tools, messages, thinking=adaptive, effort)
    if refusal: raise
    if max_tokens: raise
    messages.append(assistant content)
    if no tool_use:
        if toolbox.finished: break
        messages.append(user: "请继续，用工具完成交付物")
        continue
    results = [execute(tool) for tool in tool_uses]
    messages.append(user: results)   # 所有 tool_result 放在同一条 user 消息
    if toolbox.finished: break
```

- 每次请求都带 `thinking: {"type": "adaptive"}`；
- `output_config.effort` 来自 `mathmodel.json`，默认 `high`；
- 不在每次迭代重发系统提示的副本；系统提示作为 `system` 字段传入；
- 工具结果一次性成组返回，避免训练模型产生「并行调用会被拆散」的错误预期；
- 完整消息写入 `transcripts/*.json`，便于复盘与计费。

## 7. 失败模式

| 失败 | 表现 | 处理 |
|---|---|---|
| 未安装 `anthropic` | `run` 报依赖错误 | `pip install -e ".[llm]"` |
| 无 API Key | 认证失败 | 设置 `ANTHROPIC_API_KEY` 或 `ant auth login` |
| 网络/代理 | 连接错误 | 检查 `ANTHROPIC_BASE_URL` / 代理 |
| 达到迭代上限 | `RuntimeError` | 调大 `max_iterations` 或拆分阶段 |
| 契约反复不过 | `finish_stage` 返回 error 列表 | 人工 `validate` 定位，必要时 `gate revise` |
| LaTeX 缺失 | `compile_latex` 报未找到引擎 | 安装 TeX Live / MiKTeX |
| PDF 文本无法提取 | 海报团队信息检查降级为 warn | 人工确认，或安装 PyMuPDF |

## 8. 扩展点

### 新增阶段

1. 在 `stages.py` 增加 `Stage(...)`；
2. 在 `contracts.py` 注册 `_check_xxx`；
3. 在 `prompts.STAGE_METHOD` 增加工作方法；
4. 在 `skills/` 放入对应 `SKILL.md`；
5. 在 `tests/` 增加契约测试；
6. 更新 README 的流水线表。

### 新增工具

1. 在 `TOOL_SCHEMAS` 增加 schema（`additionalProperties: false`，全部字段 required）；
2. 在 `ToolBox.execute` 注册实现；
3. 保证路径经过 `_resolve`，外部命令无 shell；
4. 增加单元测试，覆盖越界与失败路径。

### 替换模型

`AgentConfig.model` 与 `effort` 可直接改。若换用非 Anthropic 模型，需要替换 `llm.py`
的客户端与消息格式，但工具 schema、契约、状态机可以复用。

## 9. 为什么不用现成 Agent 框架

- 本项目的核心价值是「阶段 + 契约 + 门禁」的**领域结构**，不是通用编排；
- 引入框架会增加依赖与抽象层，反而掩盖状态机；
- 30 行 `while` 循环 + 7 个工具足够，且完全可读、可审计；
- 需要更复杂能力时，可以把 `ToolBox` 与 `contracts` 接入任意框架，不需要重写。

## 10. 已知限制

- 契约是启发式的：能拦截「缺失/空/占位」，不能判断「模型是否合理」；
- PDF 页数与文本提取依赖第三方库，压缩对象流下正则回退可能失效；
- 单进程顺序执行，子问题不能并行；
- 只为中文竞赛链路设计，英文/Word 链路尚未接入；
- 示例数据为确定性生成，不是真实园区数据。
