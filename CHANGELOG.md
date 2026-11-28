# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 与
[Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [1.0.0] - 2026-11-28

### Added

- 六段式建模流水线：赛题分析 → 建模推导 → 编程求解 → 图表生成 → 论文撰写 → 海报输出。
- 状态机与人工门禁：`pending/running/awaiting_gate/approved/rejected/blocked`。
- 机器契约：每个阶段至少 4 项检查，区分 error 与 warn。
- Claude tool-use 循环：文件读写、Python 执行、LaTeX 编译、阶段验收。
- 离线模式：`mathmodel run --offline` 生成可交给任意 Agent 的阶段简报。
- 7 个实际使用的 Skill：`comp-prob-analysis`、`comp-modeling`、`comp-code`、
  `paper-figure`、`comp-paper-zh`、`comp-compile-zh`、`paper-poster`。
- 完整示例：微网滚动调度（代码、结果、3 张图、12 页论文、A0 海报）。
- `RUN_REPORT.md`：阶段状态、门禁时间线、交付物、校验结果、token 用量。
- 26 个测试与 GitHub Actions CI（Python 3.10–3.12）。
- 课程作业海报（A0 竖版）随 Release 发布。

### Security

- 工具层路径沙箱：拒绝绝对路径与 `..`，`resolve()` 后必须位于项目根内。
- 不开放任意 shell；Python 与 LaTeX 通过白名单命令执行，带超时。

[1.0.0]: https://github.com/yhsun060421/math-model-agent/releases/tag/v1.0.0
