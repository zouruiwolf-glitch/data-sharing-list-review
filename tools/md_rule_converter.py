#!/usr/bin/env python3
"""
规则 Markdown → JSON 转换器（CLI 版规则对照面板）

用于将自然语言规则文档（docs/refrences/*.md）转换为结构化 JSON 规则草稿，
并与现有 rules/*.json 进行差异对比，辅助人工确认后保存。

用法：
    python tools/md_rule_converter.py --md docs/refrences/5-data-share-pilot-run.md --json rules/5-data-share-pilot-run.json
    python tools/md_rule_converter.py --md docs/refrences/5-data-share-pilot-run.md --output draft.json
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def extract_rule_blocks(md_text: str) -> List[Dict[str, Any]]:
    """
    从 Markdown 文本中启发式提取规则块。

    返回每个规则块的基本信息：
    - rule_id: 规则编号
    - name: 规则名称（从章节标题推断）
    - raw_text: 原始文本片段
    - hints: 提取到的关键词提示（必填、枚举、数值范围等）
    """
    blocks: List[Dict[str, Any]] = []

    # 按二级/三级标题切分规则块
    sections = re.split(r"\n(?=##+\s+)", md_text)

    for section in sections:
        section = section.strip()
        if not section:
            continue

        # 提取规则编号
        rule_id_match = re.search(r"规则编号建议：[`\"']?([\w\-]+)[`\"']?", section)
        rule_id = rule_id_match.group(1) if rule_id_match else None

        # 提取标题作为规则名称
        title_match = re.search(r"^#+\s+(.*?)$", section, re.MULTILINE)
        name = title_match.group(1).strip() if title_match else ""
        # 清理标题中的规则编号前缀
        name = re.sub(r"^\d+\.\d+\s+", "", name)

        if not rule_id and not name:
            continue

        hints: Dict[str, Any] = {}

        # 必填检测
        if any(kw in section for kw in ["必填", "不能为空", "不得为空", "必须填写"]):
            hints["required"] = True

        # 枚举检测
        enum_match = re.search(r"有效值[为是][:：]?\s*([^\n]+)", section)
        if enum_match:
            values = [v.strip() for v in re.split(r"[,，、/]", enum_match.group(1)) if v.strip()]
            hints["enum"] = values

        # 数值范围检测
        range_match = re.search(r"([\d,]+)\s*条.*?[大大于>](\d+)", section)
        if range_match:
            hints["threshold"] = int(range_match.group(2).replace(",", ""))

        # 格式检测
        if "不得仅填写纯数字" in section:
            hints["format"] = "not_pure_number"
        if "不得为负数" in section:
            hints["format"] = "positive_integer"
        if "不得填写为 `/`" in section:
            hints["format"] = "not_only_slash"

        # 条件检测
        if "且" in section and ("为空 -> 不通过" in section or "必填" in section):
            hints["conditional"] = True

        # 敏感词检测
        if "敏感" in section and any(kw in section for kw in ["身份证", "手机号", "银行卡", "地址"]):
            hints["sensitive"] = True

        # 语义判断（L3）
        if "业务无关" in section or "语义" in section or "是否" in name:
            hints["semantic"] = True

        blocks.append({
            "rule_id": rule_id,
            "name": name,
            "raw_text": section[:500] + ("..." if len(section) > 500 else ""),
            "hints": hints,
        })

    return blocks


def infer_json_rules(blocks: List[Dict[str, Any]], document_type: str) -> Dict[str, Any]:
    """根据提取的规则块，生成建议的 JSON 规则结构。"""
    rules: List[Dict[str, Any]] = []
    for idx, block in enumerate(blocks):
        rule_id = block.get("rule_id") or f"AUTO-{idx + 1}"
        name = block.get("name", "")
        hints = block.get("hints", {})

        layer = "L1"
        if hints.get("semantic"):
            layer = "L3"
            rule_type = "semantic_check"
        elif hints.get("sensitive"):
            layer = "L2"
            rule_type = "sensitive_keyword"
        elif hints.get("format"):
            rule_type = "format"
        elif hints.get("enum"):
            rule_type = "enum"
        elif hints.get("conditional"):
            rule_type = "conditional_required"
        elif hints.get("required"):
            rule_type = "required"
        else:
            rule_type = "required"

        rule: Dict[str, Any] = {
            "id": rule_id,
            "name": name,
            "layer": layer,
            "type": rule_type,
            "field_path": "【需人工确认】",
            "field_name": "【需人工确认】",
            "severity": "high" if hints.get("required") or hints.get("conditional") else "medium",
            "message": f"{name}不符合要求",
            "suggestion": "请根据规则要求修改",
            "enabled": True,
        }

        if rule_type == "format":
            rule["format"] = hints.get("format", "")
        if rule_type == "enum":
            rule["values"] = hints.get("enum", [])
        if rule_type == "semantic_check":
            rule["prompt"] = f"判断以下值是否违反规则：{name}"
        if rule_type == "sensitive_keyword":
            rule["keywords"] = ["身份证", "ID_CARD", "手机号", "PHONE", "银行卡", "BANK_CARD", "地址", "ADDRESS"]

        rules.append(rule)

    return {
        "document_type": document_type,
        "version": "draft",
        "rules": rules,
    }


def load_existing_json(json_path: Path) -> Optional[Dict[str, Any]]:
    if not json_path.exists():
        return None
    with json_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def compare_with_existing(draft: Dict[str, Any], existing: Optional[Dict[str, Any]]) -> List[str]:
    """对比草稿与现有 JSON 的差异，返回可读文本。"""
    lines: List[str] = []
    if existing is None:
        lines.append("⚠️ 现有 JSON 规则文件不存在，此为全新草稿。")
        return lines

    draft_ids = {r["id"] for r in draft.get("rules", [])}
    existing_ids = {r["id"] for r in existing.get("rules", [])}

    added = draft_ids - existing_ids
    removed = existing_ids - draft_ids
    common = draft_ids & existing_ids

    if added:
        lines.append(f"✅ MD 中新增规则：{', '.join(sorted(added))}")
    if removed:
        lines.append(f"❌ MD 中缺失规则（现有 JSON 中有）：{', '.join(sorted(removed))}")
    if not added and not removed:
        lines.append("✅ 规则数量一致，无增删。")

    # 检查同名规则字段差异
    draft_map = {r["id"]: r for r in draft.get("rules", [])}
    existing_map = {r["id"]: r for r in existing.get("rules", [])}
    diff_count = 0
    for rid in common:
        d_rule = draft_map[rid]
        e_rule = existing_map[rid]
        diff_keys = [k for k in set(d_rule) | set(e_rule) if d_rule.get(k) != e_rule.get(k)]
        if diff_keys:
            diff_count += 1
            if diff_count <= 3:
                lines.append(f"⚠️ 规则 {rid} 字段存在差异：{diff_keys}")
    if diff_count > 3:
        lines.append(f"... 另有 {diff_count - 3} 条规则存在字段差异")

    return lines


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="规则 Markdown → JSON 转换器")
    parser.add_argument("--md", required=True, help="输入 Markdown 规则文件路径")
    parser.add_argument("--json", help="现有 JSON 规则文件路径（用于差异对比）")
    parser.add_argument("--output", "-o", help="输出草稿 JSON 文件路径")
    parser.add_argument("--doc-type", help="文档类型标识（如 5-data-share-pilot-run）")
    args = parser.parse_args(argv)

    md_path = Path(args.md)
    if not md_path.exists():
        print(f"错误：Markdown 文件不存在: {md_path}", file=sys.stderr)
        return 1

    md_text = md_path.read_text(encoding="utf-8")
    document_type = args.doc_type or md_path.stem

    blocks = extract_rule_blocks(md_text)
    draft = infer_json_rules(blocks, document_type)

    existing = None
    if args.json:
        existing = load_existing_json(Path(args.json))

    print(f"\n{'=' * 60}")
    print(f"文件：{md_path.name}")
    print(f"文档类型：{document_type}")
    print(f"识别到规则块：{len(blocks)} 个")
    print(f"生成规则数：{len(draft['rules'])} 条")
    print(f"{'=' * 60}\n")

    print("【规则对照】")
    for block in blocks:
        rule_id = block.get("rule_id") or "未编号"
        name = block.get("name", "")
        hints = block.get("hints", {})
        status = "✅ 可自动推断" if hints else "⚠️ 需人工确认"
        print(f"  {status} [{rule_id}] {name}")
        if hints:
            hint_str = ", ".join(f"{k}={v}" for k, v in hints.items())
            print(f"      提示: {hint_str}")

    print(f"\n【差异对比】")
    diff_lines = compare_with_existing(draft, existing)
    for line in diff_lines:
        print(f"  {line}")

    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(draft, f, ensure_ascii=False, indent=2)
        print(f"\n✅ 草稿已保存: {output_path}")
    else:
        print(f"\n💡 使用 --output <path> 可保存草稿 JSON")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
