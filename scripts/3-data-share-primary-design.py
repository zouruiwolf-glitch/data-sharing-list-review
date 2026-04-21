"""
附件1-3：数据共享清单（初设环节）数据提取脚本
"""

from __future__ import annotations

import json
import re
import sys
import zipfile
from typing import Any, Dict, List
from xml.etree import ElementTree as ET


NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
EXPECTED_HEADERS = ["序号", "数据资源名称", "数据资源摘要", "数据更新频率"]


def normalize_text(text: str) -> str:
    text = text.replace("\u3000", " ").replace("\t", " ").replace("\n", " ").strip()
    text = re.sub(r"\s+", " ", text)
    return text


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
    if body is None:
        return []
    return list(body)


def _safe_get(row: List[str], idx: int) -> str:
    if idx < 0 or idx >= len(row):
        return ""
    return normalize_text(row[idx])


def _build_mapping(headers: List[str]) -> Dict[str, int]:
    mapping: Dict[str, int] = {}
    normalized = [normalize_header(h) for h in headers]
    for i, cell in enumerate(normalized):
        if "序号" in cell:
            mapping["serial_no"] = i
        elif "数据资源名称" in cell:
            mapping["data_resource_name"] = i
        elif "数据资源摘要" in cell:
            mapping["data_resource_summary"] = i
        elif "数据更新频率" in cell:
            mapping["data_update_frequency"] = i
    return mapping


def _is_placeholder_row(serial_no: str) -> bool:
    s = normalize_text(serial_no)
    return s in {"例", "示例", "样例", "...", "……"}


def extract_3_data_share_primary_design(docx_path: str) -> Dict[str, Any]:
    nodes = _docx_body_nodes(docx_path)

    paragraphs: List[str] = []
    tables: List[List[List[str]]] = []
    for node in nodes:
        if node.tag.endswith("}p"):
            text = _extract_paragraph_text(node)
            if text:
                paragraphs.append(text)
        elif node.tag.endswith("}tbl"):
            rows = _extract_table_rows(node)
            if rows:
                tables.append(rows)

    title_text = " ".join(paragraphs[:3]) if paragraphs else ""
    title_detected = all(k in title_text for k in ["附件1-3", "数据共享清单", "初设环节"])

    table_found = False
    target_rows: List[List[str]] = []
    missing_headers: List[str] = []
    headers: List[str] = []
    records: List[Dict[str, Any]] = []

    if tables:
        # 当前模板只有一张主表，取第一张
        target_rows = tables[0]
        table_found = True

    if table_found and target_rows:
        headers = target_rows[0]
        mapping = _build_mapping(headers)
        reverse = {
            "serial_no": "序号",
            "data_resource_name": "数据资源名称",
            "data_resource_summary": "数据资源摘要",
            "data_update_frequency": "数据更新频率",
        }
        missing_headers = [v for k, v in reverse.items() if k not in mapping]

        for i, row in enumerate(target_rows[1:], start=2):
            if not any(normalize_text(c) for c in row):
                continue
            serial_no = _safe_get(row, mapping.get("serial_no", -1))
            if _is_placeholder_row(serial_no):
                continue

            records.append(
                {
                    "row_index": i,
                    "serial_no": serial_no,
                    "data_resource_name": _safe_get(row, mapping.get("data_resource_name", -1)),
                    "data_resource_summary": _safe_get(row, mapping.get("data_resource_summary", -1)),
                    "data_update_frequency": _safe_get(row, mapping.get("data_update_frequency", -1)),
                }
            )

    notes_start = -1
    for i, p in enumerate(paragraphs):
        if p.startswith("说明") or p.startswith("说明:") or p.startswith("说明："):
            notes_start = i
            break
    notes_detected = notes_start >= 0

    output: Dict[str, Any] = {
        "document_type": "3-data-share-primary-design",
        "table_found": table_found,
        "headers": headers,
        "records": records,
        "explain_rules": {
            "data_resource_name_definition": "填写本项目产生的数据资源名称，例如人口信息。",
            "data_resource_summary_definition": "描述资源应用场景及解决的问题。",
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
        print("Usage: python 3-data-share-primary-design.py <docx_path>")
        return 1
    result = extract_3_data_share_primary_design(argv[1])
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
