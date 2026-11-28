#!/usr/bin/env python3
r"""把 figures/ 下的 SVG 转为 PDF（论文 \includegraphics 需要）。

依赖：pip install pymupdf（可选）。没有依赖时，SVG 本身已满足数据图交付，
论文可改用 SVG 转换后的 PDF 或直接引用 PNG。
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    try:
        import fitz  # type: ignore
    except ImportError:
        print("未安装 pymupdf，跳过 SVG→PDF。pip install pymupdf")
        return
    for svg in sorted((ROOT / "figures").glob("*.svg")):
        doc = fitz.open(str(svg))
        pdf = doc.convert_to_pdf()
        out = svg.with_suffix(".pdf")
        out.write_bytes(pdf)
        print(f"{out.name}  {len(pdf)} B")


if __name__ == "__main__":
    main()
