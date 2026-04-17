"""
批量审核 — 跨文档共性问题分析器（v3.1）

功能：
1. 纯 Python 统计高频问题字段、规则类型、优先级分布
2. 调用 LLM 对全量 issue 文本进行语义归纳，生成共性问题与治理建议
"""

import json
from collections import Counter
from typing import Any, Dict, List, Optional

from core.llm_client import BaseLLMClient


def summarize_issues(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """对所有文档的 issues 做统计聚合。"""
    all_issues: List[Dict[str, Any]] = []
    for r in results:
        for issue in r.get("issues", []):
            all_issues.append(
                {
                    "doc": r.get("file_name", "unknown"),
                    "field": getattr(issue, "field_name", "") or "",
                    "message": getattr(issue, "message", "") or "",
                    "severity": getattr(issue, "severity", "medium") or "medium",
                    "rule": getattr(issue, "rule_name", "") or "",
                }
            )

    severity_counter = Counter(i["severity"] for i in all_issues)
    field_counter = Counter(i["field"] for i in all_issues if i["field"])
    message_counter = Counter(i["message"] for i in all_issues if i["message"])

    # 文档维度：问题最多的文档
    doc_counter = Counter(i["doc"] for i in all_issues)

    return {
        "total_issues": len(all_issues),
        "severity_counts": dict(severity_counter.most_common()),
        "top_fields": field_counter.most_common(5),
        "top_messages": message_counter.most_common(5),
        "top_docs": doc_counter.most_common(5),
        "docs_with_issues": len([d for d, c in doc_counter.items() if c > 0]),
        "docs_without_issues": len(results) - len([d for d, c in doc_counter.items() if c > 0]),
    }


def _build_llm_prompt(results: List[Dict[str, Any]]) -> str:
    """构造 LLM 用的跨文档归纳 Prompt。"""
    samples = []
    for r in results:
        doc_name = r.get("file_name", "unknown")
        issues = r.get("issues", [])
        if not issues:
            continue
        issue_texts = []
        for issue in issues:
            field = getattr(issue, "field_name", "") or "全局"
            msg = getattr(issue, "message", "")
            sev = getattr(issue, "severity", "medium")
            issue_texts.append(f"  - [{sev}] {field}: {msg}")
        samples.append(f"文档: {doc_name}\n" + "\n".join(issue_texts))

    sample_block = "\n\n".join(samples[:20])  # 限制上下文长度

    return (
        "你是数据治理专家。请阅读以下批量审核结果中各文档发现的问题，"
        "归纳出「跨文档共性问题」与「整改优先级建议」。\n\n"
        "要求：\n"
        "1. 共性问题：用 3-5 条 bullet 说明哪些字段/规则类型反复出现。\n"
        "2. 整改建议：针对高频问题给出可落地的治理动作（如补充字典、统一枚举值格式等）。\n"
        "3. 语气简洁、面向业务人员。\n\n"
        "---\n"
        f"{sample_block}\n"
        "---\n"
    )


def llm_summarize(results: List[Dict[str, Any]], llm_client: Optional[BaseLLMClient]) -> Optional[str]:
    """调用 LLM 生成跨文档共性问题分析。"""
    if llm_client is None or not results:
        return None

    # 如果没有 issue，无需 LLM
    total_issues = sum(len(r.get("issues", [])) for r in results)
    if total_issues == 0:
        return "本次批量审核未发现明显问题，各文档均符合规范。"

    prompt = _build_llm_prompt(results)
    try:
        return llm_client.generate(prompt)
    except Exception:
        return None


def format_batch_analysis(summary: Dict[str, Any], llm_text: Optional[str] = None) -> str:
    """把统计结果与 LLM 分析格式化为 Markdown 片段。"""
    lines = [
        "## 跨文档共性问题分析",
        "",
        "### 问题统计",
        "",
        f"- **问题总数**：{summary['total_issues']} 条",
        f"- **涉及文档**：{summary['docs_with_issues']} / {summary['docs_with_issues'] + summary['docs_without_issues']} 个",
    ]

    sev = summary.get("severity_counts", {})
    if sev:
        parts = ", ".join(f"{k}: {v}" for k, v in sev.items())
        lines.append(f"- **优先级分布**：{parts}")

    top_msgs = summary.get("top_messages", [])
    if top_msgs:
        lines.append("")
        lines.append("**高频问题 Top 5**：")
        for msg, count in top_msgs:
            lines.append(f"- {msg}（{count} 次）")

    top_fields = summary.get("top_fields", [])
    if top_fields:
        lines.append("")
        lines.append("**高频字段 Top 5**：")
        for field, count in top_fields:
            lines.append(f"- `{field}`（{count} 次）")

    if llm_text:
        lines.append("")
        lines.append("### LLM 智能归纳")
        lines.append("")
        lines.append(llm_text)
    else:
        lines.append("")
        lines.append("> 💡 提示：使用 `--llm openai` 可启用 LLM 对共性问题进行深度归纳。")

    lines.append("")
    return "\n".join(lines)
