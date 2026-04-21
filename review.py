#!/usr/bin/env python3
"""
数据共享清单审核 — 统一执行入口（v3.1）

用法：
    python review.py --input "附件1-5：数据共享清单（试运行环节）.docx" --style government
    python review.py --input "batch.zip" --style friendly --output-dir ./reports
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from core.docx_exporter import markdown_to_docx
from core.llm_client import BaseLLMClient, create_llm_client
from core.parser import DocxParser
from core.quality_checker import check_extraction_quality
from core.audit_logger import generate_trend_report, save_audit_record
from core.batch_analyzer import format_batch_analysis, llm_summarize, summarize_issues
from core.report_generator import ReportGenerator
from core.rule_engine import Issue, RuleEngine
from extractors.pilot_run import PilotRunExtractor
from extractors.primary_acceptance import PrimaryAcceptanceExtractor
from extractors.primary_design_demand import PrimaryDesignDemandExtractor
from extractors.project_approval import ProjectApprovalExtractor
from extractors.share_primary_design import SharePrimaryDesignExtractor

# ------------------------------------------------------------------
# 文档类型映射表
# ------------------------------------------------------------------
DOCUMENT_MAP: List[Tuple[str, str, Any]] = [
    ("附件1-1：数据需求清单（立项环节）", "1-data-demand-project-approval", ProjectApprovalExtractor),
    ("附件1-2：数据需求清单（初设环节）", "2-data-demand-primary-design", PrimaryDesignDemandExtractor),
    ("附件1-3：数据共享清单（初设环节）", "3-data-share-primary-design", SharePrimaryDesignExtractor),
    ("附件1-4：数据共享清单（初验环节）", "4-data-share-primary-acceptance", PrimaryAcceptanceExtractor),
    ("附件1-5：数据共享清单（试运行环节）", "5-data-share-pilot-run", PilotRunExtractor),
]


def detect_document_type(file_name: str) -> Tuple[str, str, Any]:
    """根据文件名识别文档类型和对应提取器。"""
    lower_name = file_name.lower()
    for keyword, doc_type, extractor in DOCUMENT_MAP:
        if keyword in file_name:
            return keyword, doc_type, extractor
    # 模糊匹配兜底（全部提取器已迁移到 v3.0）
    if "立项" in file_name or "project-approval" in lower_name:
        return "", "1-data-demand-project-approval", ProjectApprovalExtractor
    if "初设需求" in file_name or "primary-design-demand" in lower_name:
        return "", "2-data-demand-primary-design", PrimaryDesignDemandExtractor
    if "初设共享" in file_name or "primary-design-share" in lower_name:
        return "", "3-data-share-primary-design", SharePrimaryDesignExtractor
    if "初验" in file_name or "primary-acceptance" in lower_name:
        return "", "4-data-share-primary-acceptance", PrimaryAcceptanceExtractor
    if "试运行" in file_name or "pilot-run" in lower_name:
        return "", "5-data-share-pilot-run", PilotRunExtractor
    if "模拟" in file_name or "mock" in lower_name:
        return "", "5-data-share-pilot-run", PilotRunExtractor
    return "", "", None


def review_single(docx_path: Path, style: str = "government", llm_client: Optional[BaseLLMClient] = None) -> Dict[str, Any]:
    """单文档审核流程。"""
    keyword, doc_type, extractor_cls = detect_document_type(docx_path.name)

    if not doc_type:
        raise ValueError(f"无法识别文档类型: {docx_path.name}")

    if extractor_cls is None:
        raise NotImplementedError(f"文档类型 {doc_type} 的提取器尚未迁移到 v3.0，请稍后重试。")

    # 1. 提取（带异常保护）
    try:
        parser = DocxParser(str(docx_path))
        extractor = extractor_cls(parser)
        extraction = extractor.to_dict(extractor.extract())
    except zipfile.BadZipFile:
        raise ValueError(f"文档格式损坏或不是有效的 docx 文件: {docx_path.name}")
    except Exception as exc:
        raise RuntimeError(f"文档解析失败 [{docx_path.name}]: {exc}") from exc

    # 2. 提取质量检查
    try:
        quality_report = check_extraction_quality(extraction)
    except Exception as exc:
        print(f"⚠️ 质量检查异常，继续审核: {exc}", file=sys.stderr)
        quality_report = {"score": 0, "grade": "未知", "checks": [], "messages": []}

    # 3. 规则引擎
    rules_path = Path(__file__).resolve().parent / "rules" / f"{doc_type}.json"
    if not rules_path.exists():
        print(f"⚠️ 规则文件不存在: {rules_path}，跳过规则审核。", file=sys.stderr)
        issues = []
    else:
        engine = RuleEngine(rules_path, llm_client=llm_client)
        issues = engine.execute(extraction)

    # 4. 报告生成
    generator = ReportGenerator()
    md_content = generator.generate(extraction, issues, style=style, quality_report=quality_report)

    return {
        "doc_type": doc_type,
        "file_name": docx_path.name,
        "extraction": extraction,
        "issues": issues,
        "quality_report": quality_report,
        "md_content": md_content,
        "conclusion": generator._conclusion_from_issues(issues),
    }


def review_batch(zip_path: Path, style: str, output_dir: Path, llm_client: Optional[BaseLLMClient] = None) -> List[Dict[str, Any]]:
    """批量审核流程（带进度提示）。"""
    tmp_dir = Path(tempfile.mkdtemp(prefix="review_batch_"))
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(tmp_dir)

        # 先统计符合条件的文档总数
        all_files = list(tmp_dir.rglob("*"))
        docx_files = []
        for file_path in all_files:
            if file_path.suffix.lower() not in (".docx", ".doc"):
                continue
            _, doc_type, extractor_cls = detect_document_type(file_path.name)
            if doc_type and extractor_cls is not None:
                docx_files.append(file_path)

        total = len(docx_files)
        print(f"发现 {total} 个待审核文档")
        if total == 0:
            print("⚠️ 压缩包中未发现可识别的文档", file=sys.stderr)
            return []

        results: List[Dict[str, Any]] = []
        for idx, file_path in enumerate(sorted(docx_files), 1):
            print(f"[{idx}/{total}] 正在审核: {file_path.name}")
            try:
                result = review_single(file_path, style=style, llm_client=llm_client)
                results.append(result)
                conclusion = result["conclusion"].replace("✅ ", "").replace("⚠️ ", "").replace("❌ ", "").strip()
                issues_count = len(result["issues"])
                print(f"    -> {conclusion}，发现 {issues_count} 个问题")
            except Exception as exc:
                print(f"    -> ❌ 失败: {exc}", file=sys.stderr)

        return results
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def save_reports(result: Dict[str, Any], output_dir: Path, with_docx: bool = True) -> Dict[str, Path]:
    """保存单个文档的 Markdown 和 Word 报告。"""
    base_name = Path(result["file_name"]).stem + "-审核报告"
    md_path = output_dir / f"{base_name}.md"
    docx_path = output_dir / f"{base_name}.docx"

    output_dir.mkdir(parents=True, exist_ok=True)

    md_path.write_text(result["md_content"], encoding="utf-8")
    saved = {"md": md_path}

    if with_docx:
        try:
            markdown_to_docx(md_path, docx_path)
            saved["docx"] = docx_path
        except Exception as exc:
            print(f"⚠️ Word 转换失败: {exc}", file=sys.stderr)

    return saved


def generate_batch_summary(results: List[Dict[str, Any]], zip_name: str, style: str, llm_client: Optional[BaseLLMClient] = None) -> str:
    """生成批量审核总览报告的 Markdown。"""
    summary = summarize_issues(results)
    llm_text = llm_summarize(results, llm_client)
    analysis_md = format_batch_analysis(summary, llm_text)

    lines = [
        "# 数据共享清单批量审核报告",
        "",
        "## 审核概览",
        "",
        f"- **压缩包名称**：{zip_name}",
        f"- **文档总数**：{len(results)} 个",
    ]

    conclusions = {"通过": 0, "需人工复核": 0, "不通过": 0}
    for r in results:
        c = r["conclusion"].replace("✅ ", "").replace("⚠️ ", "").replace("❌ ", "").strip()
        conclusions[c] = conclusions.get(c, 0) + 1

    lines.append(f"- **通过**：{conclusions.get('通过', 0)} 个")
    lines.append(f"- **需人工复核**：{conclusions.get('需人工复核', 0)} 个")
    lines.append(f"- **不通过**：{conclusions.get('不通过', 0)} 个")
    lines.append("")
    lines.append("## 文档审核结果汇总表")
    lines.append("")
    lines.append("| 序号 | 文档名称 | 文档类型 | 审核结论 | 高优先级 | 中优先级 | 低优先级 |")
    lines.append("|:---:|:---|:---|:---|:---:|:---:|:---:|")

    for idx, r in enumerate(results, 1):
        file_name = r["file_name"]
        doc_type = r["doc_type"]
        conclusion = r["conclusion"]
        issues = r["issues"]
        h = sum(1 for i in issues if i.severity == "high")
        m = sum(1 for i in issues if i.severity == "medium")
        l = sum(1 for i in issues if i.severity == "low")
        lines.append(f"| {idx} | {file_name} | {doc_type} | {conclusion} | {h} | {m} | {l} |")

    lines.append("")
    lines.append(analysis_md)
    lines.append("## 后续建议")
    lines.append("")
    lines.append("1. 优先处理标记为“不通过”的文档")
    lines.append("2. 对“需人工复核”的文档进行人工确认")
    lines.append("3. 整改完成后可单独重新提交审核")
    lines.append("")
    return "\n".join(lines)


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="数据共享清单智能审核 — v3.1 统一入口")
    parser.add_argument("--input", "-i", required=True, help="输入文件（docx 或 zip）")
    parser.add_argument("--style", "-s", default="government", choices=["government", "friendly", "technical"], help="报告风格")
    parser.add_argument("--output-dir", "-o", default=".", help="报告输出目录")
    parser.add_argument("--no-docx", action="store_true", help="不生成 Word 文档")
    parser.add_argument("--llm", default="auto", choices=["auto", "mock", "openai"], help="LLM 客户端类型")
    parser.add_argument("--no-log", action="store_true", help="不保存审核记录")
    parser.add_argument("--trend", action="store_true", help="生成趋势统计报告并退出")
    args = parser.parse_args(argv)

    # 趋势报告模式
    if args.trend:
        trend_md = generate_trend_report()
        trend_path = Path(args.output_dir) / "审核趋势统计报告.md"
        trend_path.parent.mkdir(parents=True, exist_ok=True)
        trend_path.write_text(trend_md, encoding="utf-8")
        print(f"✅ 趋势报告已保存: {trend_path}")
        return 0

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"错误：输入文件不存在: {input_path}", file=sys.stderr)
        return 1

    output_dir = Path(args.output_dir)
    llm_client = create_llm_client(args.llm)

    is_batch = input_path.suffix.lower() in (".zip", ".rar", ".7z")

    if is_batch:
        results = review_batch(input_path, args.style, output_dir, llm_client=llm_client)
        summary_md = generate_batch_summary(results, input_path.name, args.style, llm_client=llm_client)
        output_dir.mkdir(parents=True, exist_ok=True)
        summary_path = output_dir / "批量审核总览报告.md"
        summary_path.write_text(summary_md, encoding="utf-8")
        print(f"✅ 批量总览报告已保存: {summary_path}")

        for result in results:
            saved = save_reports(result, output_dir, with_docx=not args.no_docx)
            print(f"✅ {result['file_name']} -> {saved.get('md')} {'+ ' + str(saved.get('docx')) if 'docx' in saved else ''}")
            if not args.no_log:
                save_audit_record(result, extra={"batch_id": input_path.name, "style": args.style})
    else:
        result = review_single(input_path, style=args.style, llm_client=llm_client)
        saved = save_reports(result, output_dir, with_docx=not args.no_docx)
        print(f"✅ 审核完成: {result['conclusion']}")
        print(f"   Markdown: {saved['md']}")
        if "docx" in saved:
            print(f"   Word:     {saved['docx']}")
        if not args.no_log:
            save_audit_record(result, extra={"style": args.style})

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
