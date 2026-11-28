# Release 发布包

本目录存放随 GitHub Release 发布的课程作业交付物。

## 资产

| 文件 | 说明 |
|---|---|
| `数学建模中的人机协同_海报_孙毅恒_高海航_王璇羿.pdf` | 课程作业海报，A0 竖版 841 × 1189 mm，单页，1:√2 |
| GitHub 自动生成的 `Source code (zip/tar.gz)` | 本仓库源码快照 |

## 校验

```bash
sha256sum 数学建模中的人机协同_海报_孙毅恒_高海航_王璇羿.pdf
# a6aea7bec125dfae36ff87d4607b589e4afe2fde4c04521629adc0f00ea45c62
```

Windows PowerShell：

```powershell
Get-FileHash "数学建模中的人机协同_海报_孙毅恒_高海航_王璇羿.pdf" -Algorithm SHA256
```

## 发布说明模板

```text
v1.0.0 · MathModel Copilot

课程作业最终提交版本。

- 六段式数学建模 Agent：赛题分析 → 建模 → 求解 → 图表 → 论文 → 海报
- 7 个实际使用的 Skill（来自 math-model-skills 的 01/03 目录）
- 机器契约 + 人工门禁 + 全链路状态
- 内置微网滚动调度示例：12 页论文 + A0 海报
- 附课程作业海报 PDF（A0 竖版，1:√2）

快速开始：
  pip install -e .
  mathmodel demo ./demo
```
