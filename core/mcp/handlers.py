"""
MCP 工具执行处理器

实现 4 个 MCP 工具的具体执行逻辑
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Optional

# 确保项目根目录在路径中
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from review import (
    detect_document_type as _detect_doc_type,
    review_single,
    review_batch,
    generate_batch_summary,
    save_reports,
)
from core.audit_logger import generate_trend_report
from core.llm_client import create_llm_client


def review_document(
    file_path: str,
    style: str = "government",
    llm_mode: str = "auto"
) -> str:
    """审核单个文档"""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {path.resolve()}")

    llm_client = create_llm_client(llm_mode)
    result = review_single(path, style=style, llm_client=llm_client)

    lines = [
        f"✅ 审核完成: {result['conclusion']}",
        f"📄 文档类型: {result['doc_type']}",
        f"📊 提取质量: {result['quality_report'].get('grade', '未知')} "
        f"(评分 {result['quality_report'].get('score', 0)})",
        f"🔍 发现问题: {len(result['issues'])} 个",
        "",
        "---",
        result["md_content"],
    ]
    return "\n".join(lines)


def review_batch(
    zip_path: str,
    style: str = "government",
    llm_mode: str = "auto",
    output_dir: str = ""
) -> str:
    """批量审核"""
    path = Path(zip_path)
    if not path.exists():
        raise FileNotFoundError(f"压缩包不存在: {path.resolve()}")

    out = Path(output_dir) if output_dir else Path(tempfile.mkdtemp(prefix="review_batch_"))
    out.mkdir(parents=True, exist_ok=True)

    llm_client = create_llm_client(llm_mode)
    results = review_batch(path, style, out, llm_client=llm_client)

    summary_md = generate_batch_summary(results, path.name, style, llm_client=llm_client)
    summary_path = out / "批量审核总览报告.md"
    summary_path.write_text(summary_md, encoding="utf-8")

    for result in results:
        save_reports(result, out, with_docx=True)

    lines = [
        f"✅ 批量审核完成，共处理 {len(results)} 个文档",
        f"📁 报告输出目录: {out.resolve()}",
        "",
        "📄 生成的文件:",
    ]
    for f in sorted(out.iterdir()):
        emoji = "📋" if f.suffix == ".md" else "📝" if f.suffix == ".docx" else "📎"
        lines.append(f"  {emoji} {f.name}")
    lines.append("")
    lines.append("=== 批量审核总览报告 ===")
    lines.append(summary_md)

    return "\n".join(lines)


def get_trend_report() -> str:
    """获取趋势报告"""
    return generate_trend_report()


def detect_document_type(file_path: str) -> str:
    """识别文档类型"""
    keyword, doc_type, extractor_cls = _detect_doc_type(Path(file_path).name)
    extractor_name = extractor_cls.__name__ if extractor_cls else "未找到"
    status = "✅ 可正常审核" if extractor_cls else "❌ 暂不支持该文档类型"
    return (
        f"文件名匹配: {keyword or '（模糊匹配）'}\n"
        f"文档类型 ID: {doc_type or '未知'}\n"
        f"提取器: {extractor_name}\n"
        f"状态: {status}"
    )