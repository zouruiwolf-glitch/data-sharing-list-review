"""
Word 导出封装（v3.0 平台层）

复用 scripts/md_to_docx_enhanced.py，提供简单的函数级接口。
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path


DEFAULT_CONVERTER = Path(__file__).resolve().parent.parent / "scripts" / "md_to_docx_enhanced.py"


def markdown_to_docx(md_path: str | Path, docx_path: str | Path, converter: str | Path = "") -> None:
    """
    将 Markdown 审核报告转换为 Word 文档。

    参数：
        md_path: 输入 Markdown 文件路径
        docx_path: 输出 Word 文件路径
        converter: 可选，指定转换脚本路径
    """
    md_path = Path(md_path)
    docx_path = Path(docx_path)

    if not md_path.exists():
        raise FileNotFoundError(f"Markdown 文件不存在: {md_path}")

    script = Path(converter) if converter else DEFAULT_CONVERTER
    if not script.exists():
        raise FileNotFoundError(f"Word 转换脚本不存在: {script}")

    docx_path.parent.mkdir(parents=True, exist_ok=True)

    result = subprocess.run(
        [sys.executable, str(script), "--input", str(md_path), "--output", str(docx_path)],
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise RuntimeError(f"Word 转换失败: {result.stderr}")
