"""
附件1-1：数据需求清单（立项环节）数据提取脚本

功能：
1) 从 docx 中提取标题、主表、说明段落
2) 识别主表字段并输出结构化 records
3) 解析说明段落，输出 explain_rules
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from typing import Any, Dict, List, Tuple
from xml.etree import ElementTree as ET


NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
EXPECTED_HEADERS = ["序号", "来源方式", "所需数据资源名称", "数据资源来源部门"]


def normalize_text(text: str) -> str:
    text = text.replace("\u3000", " ").replace("\t", " ").replace("\n", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def normalize_header(text: str) -> str:
    text = normalize_text(text)
    # 统一常见全角符号和括号样式，降低模板微差异影响
    text = text.replace("（", "(").replace("）", ")").replace("：", ":")
    return text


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


def _looks_like_target_header(row: List[str]) -> bool:
    normalized = [normalize_header(c) for c in row]
    expected = [normalize_header(h) for h in EXPECTED_HEADERS]
    return normalized[: len(expected)] == expected


def _detect_header_mapping(header_row: List[str]) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    normalized = [normalize_header(c) for c in header_row]
    for idx, cell in enumerate(normalized):
        if "序号" in cell:
            mapping["serial_no"] = idx
        elif "来源方式" in cell:
            mapping["source_method"] = idx
        elif "所需数据资源名称" in cell:
            mapping["required_data_resource_name"] = idx
        elif "数据资源来源部门" in cell:
            mapping["data_resource_source_department"] = idx
    return mapping


def _is_example_row(serial_text: str) -> bool:
    return normalize_text(serial_text) in {"例", "示例", "样例"}


def _safe_get(row: List[str], idx: int) -> str:
    if idx < 0 or idx >= len(row):
        return ""
    return normalize_text(row[idx])


def _extract_rules_from_notes(notes: List[str]) -> Dict[str, Any]:
    notes_text = " ".join(notes)
    enum_values = []
    for value in ["共享", "采集", "采购"]:
        if value in notes_text:
            enum_values.append(value)

    return {
        "source_method_enum": enum_values or ["共享", "采集", "采购"],
        "source_method_definition": {
            "共享": "指省共享平台、市共享平台、区共享平台",
            "采集": "指通过本系统录入",
            "采购": "指购买社会数据",
        },
        "required_data_resource_name_definition": "需填写所需数据资源名称，例如：教育部_高等学历信息",
        "shared_source_department_requirement": "通过共享方式获取的数据资源，应说明来源单位和业务系统",
    }


def extract_1_data_demand_project_approval(docx_path: str) -> Dict[str, Any]:
    body_nodes = _docx_body_nodes(docx_path)

    paragraphs: List[str] = []
    all_tables: List[List[List[str]]] = []

    for node in body_nodes:
        if node.tag.endswith("}p"):
            text = _extract_paragraph_text(node)
            if text:
                paragraphs.append(text)
        elif node.tag.endswith("}tbl"):
            rows = _extract_table_rows(node)
            if rows:
                all_tables.append(rows)

    title_text = " ".join(paragraphs[:3]) if paragraphs else ""
    title_detected = all(
        key in title_text for key in ["附件1-1", "数据需求清单", "立项环节"]
    )

    target_table: List[List[str]] = []
    table_found = False
    for table in all_tables:
        if table and _looks_like_target_header(table[0]):
            target_table = table
            table_found = True
            break

    headers: List[str] = []
    records: List[Dict[str, Any]] = []
    missing_headers: List[str] = []

    if table_found and target_table:
        headers = target_table[0]
        mapping = _detect_header_mapping(headers)

        required_keys = [
            "serial_no",
            "source_method",
            "required_data_resource_name",
            "data_resource_source_department",
        ]
        reverse_name = {
            "serial_no": "序号",
            "source_method": "来源方式",
            "required_data_resource_name": "所需数据资源名称",
            "data_resource_source_department": "数据资源来源部门",
        }
        missing_headers = [reverse_name[k] for k in required_keys if k not in mapping]

        for i, row in enumerate(target_table[1:], start=2):
            if not any(normalize_text(c) for c in row):
                continue

            serial_no = _safe_get(row, mapping.get("serial_no", -1))
            if _is_example_row(serial_no):
                continue

            records.append(
                {
                    "row_index": i,
                    "serial_no": serial_no,
                    "source_method": _safe_get(row, mapping.get("source_method", -1)),
                    "required_data_resource_name": _safe_get(
                        row, mapping.get("required_data_resource_name", -1)
                    ),
                    "data_resource_source_department": _safe_get(
                        row, mapping.get("data_resource_source_department", -1)
                    ),
                }
            )

    notes_start = -1
    for i, p in enumerate(paragraphs):
        if p.startswith("说明") or p.startswith("说明:") or p.startswith("说明："):
            notes_start = i
            break
    notes = paragraphs[notes_start:] if notes_start >= 0 else []
    notes_detected = notes_start >= 0

    output: Dict[str, Any] = {
        "document_type": "1-data-demand-project-approval",
        "table_found": table_found,
        "headers": headers,
        "records": records,
        "explain_rules": _extract_rules_from_notes(notes) if notes_detected else {},
        "meta": {
            "title_detected": title_detected,
            "notes_detected": notes_detected,
            "missing_headers": missing_headers,
            "table_count": len(all_tables),
        },
    }
    return output


def main(argv: List[str]) -> int:
    if len(argv) < 2:
        print("Usage: python 1-data-demand-project-approval.py <docx_path>")
        return 1
    docx_path = argv[1]
    result = extract_1_data_demand_project_approval(docx_path)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
