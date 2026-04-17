"""
审核记录持久化（v3.0）

将每次审核结果以 JSON Lines 格式写入本地文件，
支持后续趋势统计、高频问题分析和历史回溯。
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_LOG_PATH = Path(__file__).resolve().parent.parent / "data" / "audit_logs.jsonl"


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat()


def save_audit_record(
    result: Dict[str, Any],
    log_path: Optional[Path] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Path:
    """
    将单条审核结果追加写入 JSONL 日志文件。

    参数：
        result: review_single / review_batch 返回的字典
        log_path: 日志文件路径（默认 data/audit_logs.jsonl）
        extra: 额外元数据（如 operator, batch_id 等）
    """
    log_path = log_path or DEFAULT_LOG_PATH
    log_path.parent.mkdir(parents=True, exist_ok=True)

    record = {
        "timestamp": _now_iso(),
        "doc_type": result.get("doc_type", ""),
        "file_name": result.get("file_name", ""),
        "conclusion": result.get("conclusion", ""),
        "issue_count": len(result.get("issues", [])),
        "severity_counts": _count_severity(result.get("issues", [])),
        "quality_score": result.get("quality_report", {}).get("score", 0),
        "quality_grade": result.get("quality_report", {}).get("grade", "未知"),
    }

    if extra:
        record.update(extra)

    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

    return log_path


def _count_severity(issues: List[Any]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for issue in issues:
        sev = getattr(issue, "severity", "medium") or "medium"
        counts[sev] = counts.get(sev, 0) + 1
    return counts


def load_audit_records(log_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """读取全部审核记录。"""
    log_path = log_path or DEFAULT_LOG_PATH
    if not log_path.exists():
        return []

    records = []
    with open(log_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records


def generate_trend_report(log_path: Optional[Path] = None, top_n: int = 5) -> str:
    """基于历史审核记录生成趋势统计 Markdown。"""
    records = load_audit_records(log_path)
    if not records:
        return "暂无审核记录。"

    total = len(records)
    pass_count = sum(1 for r in records if "通过" in r.get("conclusion", ""))
    manual_count = sum(1 for r in records if "人工复核" in r.get("conclusion", ""))
    fail_count = sum(1 for r in records if "不通过" in r.get("conclusion", ""))

    avg_score = sum(r.get("quality_score", 0) for r in records) / total if total else 0

    # 文档类型分布
    doc_type_counter: Dict[str, int] = {}
    for r in records:
        dt = r.get("doc_type", "unknown")
        doc_type_counter[dt] = doc_type_counter.get(dt, 0) + 1

    lines = [
        "# 审核趋势统计报告",
        "",
        f"- **累计审核文档**：{total} 份",
        f"- **通过**：{pass_count} 份 | **需人工复核**：{manual_count} 份 | **不通过**：{fail_count} 份",
        f"- **平均提取质量评分**：{avg_score:.1f}",
        "",
        "## 文档类型分布",
        "",
    ]
    for dt, count in sorted(doc_type_counter.items(), key=lambda x: -x[1])[:top_n]:
        lines.append(f"- {dt}: {count} 份")

    lines.append("")
    return "\n".join(lines)
