"""
附件1-4：数据共享清单（初验环节）数据提取脚本

特点：
- 表格为“资源字段 + 数据项明细”复合结构
- 明细续行会省略前置字段，需要继承上一条资源上下文
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from typing import Any, Dict, List
from xml.etree import ElementTree as ET


NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
EXPECTED_HEADERS = [
    "序号",
    "数据资源分类",
    "数据资源名称",
    "数据资源摘要",
    "数据资源技术类型",
    "数据项属性",
    "数据项类型",
    "共享类型",
    "共享条件",
    "开放类型",
    "开放条件",
    "更新周期",
]


def normalize_text(text: str) -> str:
    text = text.replace("\u3000", " ").replace("\t", " ").replace("\n", " ").strip()
    return re.sub(r"\s+", " ", text)


def normalize_header(text: str) -> str:
    return normalize_text(text).replace("（", "(").replace("）", ")").replace("：", ":")


def _extract_paragraph_text(node: ET.Element) -> str:
    text = "".join((t.text or "") for t in node.findall(".//w:t", NS))
    return normalize_text(text)


def _extract_table_rows(tbl: ET.Element) -> List[List[str]]:
    rows: List[List[str]] = []
    for tr in tbl.findall("w:tr", NS):
        cells: List[str] = []
        for tc in tr.findall("w:tc", NS):
            text = "".join((t.text or "") for t in tc.findall(".//w:t", NS))
            cells.append(normalize_text(text))
        rows.append(cells)
    return rows


def _docx_body_nodes(docx_path: str) -> List[ET.Element]:
    with zipfile.ZipFile(docx_path, "r") as zf:
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    body = root.find("w:body", NS)
    return list(body) if body is not None else []


def _safe_get(row: List[str], idx: int) -> str:
    if idx < 0 or idx >= len(row):
        return ""
    return normalize_text(row[idx])


def _build_mapping(headers: List[str], rows: List[List[str]]) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    normalized = [normalize_header(h) for h in headers]
    for i, cell in enumerate(normalized):
        if "序号" == cell:
            mapping["serial_no"] = i
        elif "数据资源分类" in cell:
            mapping["data_resource_category"] = i
        elif "数据资源名称" in cell:
            mapping["data_resource_name"] = i
        elif "数据资源摘要" in cell:
            mapping["data_resource_summary"] = i
        elif "数据资源技术类型" in cell:
            mapping["data_resource_tech_type"] = i
        elif "数据项属性" in cell:
            mapping["data_item_attribute"] = i
        elif "数据项类型" in cell:
            mapping["data_item_type"] = i
        elif "共享类型" in cell:
            mapping["share_type"] = i
        elif "共享条件" in cell:
            mapping["share_condition"] = i
        elif "开放类型" in cell:
            mapping["open_type"] = i
        elif "开放条件" in cell:
            mapping["open_condition"] = i
        elif "更新周期" in cell:
            mapping["update_cycle"] = i

    # 处理合并表头：第一行只有“数据项属性”，第二行拆为“包含数据项/数据项类型”
    # 在该模板下，数据行常比首行表头多1列（多出来的是数据项类型）
    if rows and "data_item_attribute" in mapping and len(rows[0]) > len(headers):
        base = mapping["data_item_attribute"]
        mapping["data_item_attribute"] = base
        mapping["data_item_type"] = base + 1
        mapping["share_type"] = base + 2
        mapping["share_condition"] = base + 3
        mapping["open_type"] = base + 4
        mapping["open_condition"] = base + 5
        mapping["update_cycle"] = base + 6

    return mapping


def _is_example_or_hint_row(serial_no: str, data_item_attr: str) -> bool:
    s = normalize_text(serial_no)
    item = normalize_text(data_item_attr)
    if s in {"例", "示例", "样例", "...", "……"}:
        return True
    # 第二行常见“包含数据项/数据项类型”提示行
    if "包含数据项" in item and "数据项类型" in item:
        return True
    return False


def extract_4_data_share_primary_acceptance(docx_path: str) -> Dict[str, Any]:
    nodes = _docx_body_nodes(docx_path)
    paragraphs: List[str] = []
    tables: List[List[List[str]]] = []

    for node in nodes:
        if node.tag.endswith("}p"):
            t = _extract_paragraph_text(node)
            if t:
                paragraphs.append(t)
        elif node.tag.endswith("}tbl"):
            rows = _extract_table_rows(node)
            if rows:
                tables.append(rows)

    title_text = " ".join(paragraphs[:3]) if paragraphs else ""
    title_detected = all(k in title_text for k in ["附件1-4", "数据共享清单", "初验环节"])

    table_found = len(tables) > 0
    headers: List[str] = []
    missing_headers: List[str] = []
    records: List[Dict[str, Any]] = []

    if table_found:
        main_rows = tables[0]
        headers = main_rows[0] if main_rows else []
        mapping = _build_mapping(headers, main_rows[1:])
        required_map = {
            "serial_no": "序号",
            "data_resource_category": "数据资源分类",
            "data_resource_name": "数据资源名称",
            "data_resource_summary": "数据资源摘要",
            "data_resource_tech_type": "数据资源技术类型",
            "data_item_attribute": "数据项属性",
            "data_item_type": "数据项类型",
            "share_type": "共享类型",
            "share_condition": "共享条件",
            "open_type": "开放类型",
            "open_condition": "开放条件",
            "update_cycle": "更新周期",
        }
        missing_headers = [cn for k, cn in required_map.items() if k not in mapping]

        # 父字段继承：续行复用上一行资源级字段
        parent_ctx = {
            "serial_no": "",
            "data_resource_category": "",
            "data_resource_name": "",
            "data_resource_summary": "",
            "data_resource_tech_type": "",
            "share_type": "",
            "share_condition": "",
            "open_type": "",
            "open_condition": "",
            "update_cycle": "",
        }

        for i, row in enumerate(main_rows[1:], start=2):
            if not any(normalize_text(c) for c in row):
                continue

            serial_no = _safe_get(row, mapping.get("serial_no", -1))
            data_item_attribute = _safe_get(row, mapping.get("data_item_attribute", -1))
            data_item_type = _safe_get(row, mapping.get("data_item_type", -1))
            if _is_example_or_hint_row(serial_no, data_item_attribute):
                continue
            # 续行必须有可继承的父上下文，否则按无效占位行跳过
            if not serial_no and not parent_ctx["serial_no"]:
                continue

            current = {
                "serial_no": serial_no or parent_ctx["serial_no"],
                "data_resource_category": _safe_get(
                    row, mapping.get("data_resource_category", -1)
                )
                or parent_ctx["data_resource_category"],
                "data_resource_name": _safe_get(row, mapping.get("data_resource_name", -1))
                or parent_ctx["data_resource_name"],
                "data_resource_summary": _safe_get(
                    row, mapping.get("data_resource_summary", -1)
                )
                or parent_ctx["data_resource_summary"],
                "data_resource_tech_type": _safe_get(
                    row, mapping.get("data_resource_tech_type", -1)
                )
                or parent_ctx["data_resource_tech_type"],
                "data_item_attribute": data_item_attribute,
                "data_item_type": data_item_type,
                "share_type": _safe_get(row, mapping.get("share_type", -1))
                or parent_ctx["share_type"],
                "share_condition": _safe_get(row, mapping.get("share_condition", -1))
                or parent_ctx["share_condition"],
                "open_type": _safe_get(row, mapping.get("open_type", -1))
                or parent_ctx["open_type"],
                "open_condition": _safe_get(row, mapping.get("open_condition", -1))
                or parent_ctx["open_condition"],
                "update_cycle": _safe_get(row, mapping.get("update_cycle", -1))
                or parent_ctx["update_cycle"],
            }

            for key in parent_ctx:
                if current[key]:
                    parent_ctx[key] = current[key]

            records.append({"row_index": i, **current})

    notes_start = -1
    for i, p in enumerate(paragraphs):
        if p.startswith("说明") or p.startswith("说明:") or p.startswith("说明："):
            notes_start = i
            break
    notes_detected = notes_start >= 0

    output: Dict[str, Any] = {
        "document_type": "4-data-share-primary-acceptance",
        "table_found": table_found,
        "headers": headers,
        "records": records,
        "explain_rules": {
            "data_resource_category_enum": ["基础数据类", "主题数据类", "业务数据类"],
            "data_resource_tech_type_enum": ["库表", "接口"],
            "data_item_type_enum": ["字符型", "数值型", "逻辑型"],
            "share_type_enum": ["无条件共享", "有条件共享", "不予共享"],
            "open_type_enum": ["无条件开放", "有条件开放", "不予开放"],
            "condition_required_rule": "有条件/不予共享(开放)时，需提供法律法规政策依据。",
            "update_cycle_examples": ["年", "月", "周", "日", "实时更新"],
        }
        if notes_detected
        else {},
        "meta": {
            "title_detected": title_detected,
            "notes_detected": notes_detected,
            "missing_headers": missing_headers,
            "table_count": len(tables),
        },
    }
    return output


def main(argv: List[str]) -> int:
    if len(argv) < 2:
        print("Usage: python 4-data-share-primary-acceptance.py <docx_path>")
        return 1
    result = extract_4_data_share_primary_acceptance(argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
