"""
附件1-2：数据需求清单（初设环节）数据提取脚本

文档特点：
- 附件1-2-1：数据共享需求清单（初设环节）
- 附件1-2-2：数据采集需求清单（初设环节）
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from typing import Any, Dict, List
from xml.etree import ElementTree as ET


NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

SHARE_HEADERS = [
    "序号",
    "履职业务事项",
    "应用场景",
    "共享平台名称",
    "期望共享方式",
    "所需数据资源名称",
    "所需数据项",
    "数据资源来源部门",
    "期望数据更新频率",
]

COLLECT_HEADERS = [
    "序号",
    "履职业务事项",
    "数据采集内容",
    "采集对象",
    "采集方式",
    "采集数据项",
]


def normalize_text(text: str) -> str:
    text = text.replace("\u3000", " ").replace("\t", " ").replace("\n", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_header(text: str) -> str:
    text = normalize_text(text)
    return text.replace("（", "(").replace("）", ")").replace("：", ":")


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
    if body is None:
        return []
    return list(body)


def _safe_get(row: List[str], idx: int) -> str:
    if idx < 0 or idx >= len(row):
        return ""
    return normalize_text(row[idx])


def _is_example_row(serial_text: str) -> bool:
    return normalize_text(serial_text) in {"例", "示例", "样例"}


def _build_mapping(headers: List[str], expected_headers: List[str]) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    normalized = [normalize_header(h) for h in headers]
    for i, cell in enumerate(normalized):
        for expected in expected_headers:
            if normalize_header(expected) == cell:
                mapping[expected] = i
                break
    return mapping


def _extract_share_section(rows: List[List[str]]) -> Dict[str, Any]:
    if not rows:
        return {"table_found": False, "headers": [], "records": [], "missing_headers": SHARE_HEADERS}

    headers = rows[0]
    mapping = _build_mapping(headers, SHARE_HEADERS)
    missing_headers = [h for h in SHARE_HEADERS if h not in mapping]

    records: List[Dict[str, Any]] = []
    for i, row in enumerate(rows[1:], start=2):
        if not any(normalize_text(c) for c in row):
            continue
        serial_no = _safe_get(row, mapping.get("序号", -1))
        if _is_example_row(serial_no):
            continue
        records.append(
            {
                "row_index": i,
                "serial_no": serial_no,
                "duty_business_item": _safe_get(row, mapping.get("履职业务事项", -1)),
                "application_scenario": _safe_get(row, mapping.get("应用场景", -1)),
                "sharing_platform_name": _safe_get(row, mapping.get("共享平台名称", -1)),
                "expected_sharing_method": _safe_get(row, mapping.get("期望共享方式", -1)),
                "required_data_resource_name": _safe_get(row, mapping.get("所需数据资源名称", -1)),
                "required_data_items": _safe_get(row, mapping.get("所需数据项", -1)),
                "data_resource_source_department": _safe_get(row, mapping.get("数据资源来源部门", -1)),
                "expected_data_update_frequency": _safe_get(row, mapping.get("期望数据更新频率", -1)),
            }
        )

    return {
        "table_found": True,
        "headers": headers,
        "records": records,
        "missing_headers": missing_headers,
    }


def _extract_collect_section(rows: List[List[str]]) -> Dict[str, Any]:
    if not rows:
        return {"table_found": False, "headers": [], "records": [], "missing_headers": COLLECT_HEADERS}

    headers = rows[0]
    mapping = _build_mapping(headers, COLLECT_HEADERS)
    missing_headers = [h for h in COLLECT_HEADERS if h not in mapping]

    records: List[Dict[str, Any]] = []
    for i, row in enumerate(rows[1:], start=2):
        if not any(normalize_text(c) for c in row):
            continue
        serial_no = _safe_get(row, mapping.get("序号", -1))
        if _is_example_row(serial_no):
            continue
        records.append(
            {
                "row_index": i,
                "serial_no": serial_no,
                "duty_business_item": _safe_get(row, mapping.get("履职业务事项", -1)),
                "data_collection_content": _safe_get(row, mapping.get("数据采集内容", -1)),
                "collection_target": _safe_get(row, mapping.get("采集对象", -1)),
                "collection_method": _safe_get(row, mapping.get("采集方式", -1)),
                "collected_data_items": _safe_get(row, mapping.get("采集数据项", -1)),
            }
        )

    return {
        "table_found": True,
        "headers": headers,
        "records": records,
        "missing_headers": missing_headers,
    }


def extract_2_data_demand_primary_design(docx_path: str) -> Dict[str, Any]:
    nodes = _docx_body_nodes(docx_path)

    share_table_rows: List[List[str]] = []
    collect_table_rows: List[List[str]] = []
    paragraphs: List[str] = []

    current_section = "unknown"
    for node in nodes:
        if node.tag.endswith("}p"):
            p = _extract_paragraph_text(node)
            if not p:
                continue
            paragraphs.append(p)
            if "附件1-2-1" in p:
                current_section = "share"
            elif "附件1-2-2" in p:
                current_section = "collect"
        elif node.tag.endswith("}tbl"):
            rows = _extract_table_rows(node)
            if not rows:
                continue
            if current_section == "share" and not share_table_rows:
                share_table_rows = rows
            elif current_section == "collect" and not collect_table_rows:
                collect_table_rows = rows
            else:
                # 兜底：按表头语义判定
                first_row = rows[0]
                normalized = [normalize_header(x) for x in first_row]
                if "共享平台名称" in normalized and not share_table_rows:
                    share_table_rows = rows
                elif "数据采集内容" in normalized and not collect_table_rows:
                    collect_table_rows = rows

    share_section = _extract_share_section(share_table_rows)
    collect_section = _extract_collect_section(collect_table_rows)

    doc_text = " ".join(paragraphs)
    output = {
        "document_type": "2-data-demand-primary-design",
        "share_demand": share_section,
        "collect_demand": collect_section,
        "explain_rules": {
            "sharing_platform_scope": ["省共享平台", "市共享平台", "区共享平台"],
            "expected_sharing_method_examples": ["数据库表", "接口", "离线拷贝"],
            "collection_target_examples": ["自然人", "法人", "其他管理服务对象"],
            "collection_method_examples": ["纸质/数字表单填写", "光盘刻录", "影像采集", "文件上传"],
            "avoid_duplicate_collection_rule": "可通过共享方式获取的数据，应通过共享平台统一提供，避免重复采集。",
        },
        "meta": {
            "title_1_detected": "附件1-2-1" in doc_text,
            "title_2_detected": "附件1-2-2" in doc_text,
            "paragraph_count": len(paragraphs),
        },
    }
    return output


def main(argv: List[str]) -> int:
    if len(argv) < 2:
        print("Usage: python 2-data-demand-primary-design.py <docx_path>")
        return 1
    result = extract_2_data_demand_primary_design(argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
