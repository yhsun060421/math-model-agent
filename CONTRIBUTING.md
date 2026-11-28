# 贡献指南

感谢你愿意改进 MathModel Copilot。这个项目的核心不是「支持更多功能」，
而是「让每个阶段更难被假装完成」。请围绕这个目标提交改动。

## 开发环境

```bash
git clone https://github.com/yhsun060421/math-model-agent.git
cd math-model-agent
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pytest -q
mathmodel demo ./demo --force
```

## 提交前检查

```bash
pytest -q                 # 全部测试
mathmodel demo ./demo --force   # 六段契约
mathmodel skills          # Skill 映射
```

三项都通过再提交 PR。

## 可以提交什么

- 新的赛项阶段（国赛/美赛/华为杯/MathorCup…）；
- 更稳健的契约检查（附正例与反例测试）；
- 工具层的安全加固；
- 文档修正、示例改进、错别字；
- 真实的 bug 修复。

## 不应提交什么

- API Key、`.mathmodel/transcripts/`、个人数据；
- 大体积中间文件（LaTeX aux、缓存、数据集）；
- 没有测试的新契约；
- 把 `error` 降级为 `warn` 来「让 CI 过」的改动；
- 未经授权的第三方 Skill 文档。

## 新增阶段的步骤

1. `src/mathmodel_agent/stages.py` 增加 `Stage(...)`；
2. `src/mathmodel_agent/contracts.py` 注册 `_check_xxx`；
3. `src/mathmodel_agent/prompts.py` 增加 `STAGE_METHOD`；
4. `skills/<name>/SKILL.md` 放入参考手册；
5. `tests/` 增加正例与反例；
6. 更新 `README.md` 与 `docs/STAGE_CONTRACTS.md`。

## 代码风格

- Python 3.10+，使用 `from __future__ import annotations`；
- 面向人的文本用简体中文，标识符用英文；
- 核心保持零第三方依赖；新依赖放到 optional extras；
- 契约只读、确定性、可解释。

## 提交信息

使用 Conventional Commits：

```text
feat(contracts): 增加海报团队信息检查
fix(tools): 修复 Windows 路径分隔符
docs(readme): 补充离线模式说明
test(state): 覆盖 reject 后重跑
```

## 行为准则

- 对事不对人，技术讨论保持具体；
- 不提交他人的私有数据或未授权内容；
- 尊重原始 `math-model-skills` 仓库的作者与授权。
