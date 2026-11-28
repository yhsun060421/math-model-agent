"""工具层测试：路径沙箱、读写、Python 执行与契约结束。"""

from __future__ import annotations

from pathlib import Path

from mathmodel_agent.config import AgentConfig
from mathmodel_agent.tools import ToolBox


def _box(tmp_path: Path, stage: str = "analyze") -> ToolBox:
    return ToolBox(tmp_path, stage, AgentConfig(name="测试"))


def test_write_and_read(tmp_path: Path) -> None:
    box = _box(tmp_path)
    message = box.write_file("analysis/a.md", "你好")
    assert "已写入" in message
    assert box.read_file("analysis/a.md") == "你好"


def test_path_traversal_blocked(tmp_path: Path) -> None:
    box = _box(tmp_path)
    for bad in ("../outside.txt", "C:/Windows/win.ini", "/etc/passwd"):
        output, is_error = box.execute("write_file", {"path": bad, "content": "x"})
        assert is_error, bad
        assert "路径" in output
    assert not (tmp_path.parent / "outside.txt").exists()


def test_list_files(tmp_path: Path) -> None:
    box = _box(tmp_path)
    (tmp_path / "code").mkdir()
    (tmp_path / "code" / "main.py").write_text("print(1)", encoding="utf-8")
    listing = box.list_files("**/*.py")
    assert "code/main.py" in listing


def test_run_python(tmp_path: Path) -> None:
    box = _box(tmp_path)
    (tmp_path / "code").mkdir()
    (tmp_path / "code" / "hello.py").write_text("print('hello')", encoding="utf-8")
    output = box.run_python("code/hello.py", "")
    assert "exit_code=0" in output
    assert "hello" in output


def test_finish_stage_rejects_incomplete(tmp_path: Path) -> None:
    box = _box(tmp_path)
    output = box.finish_stage("我完成了")
    assert not box.finished
    assert "拒绝结束" in output


def test_finish_stage_accepts_example() -> None:
    example = Path(__file__).resolve().parents[1] / "examples" / "microgrid-rolling"
    box = ToolBox(example, "analyze", AgentConfig.load(example))
    output = box.finish_stage("示例已完成")
    assert box.finished, output
