"""
附件1-1：数据需求清单（立项环节）提取器（v3.0）
"""

from __future__ import annotations

from typing import Any, Dict, List

from core.extractor_base import BaseExtractor, ExtractionResult
from core.parser import DocxParser, is_empty_row, normalize_header, normalize_text, safe_get


class ProjectApprovalExtractor(BaseExtractor):
    DOCUMENT_TYPE = "1-data-demand-project-approval"
    EXPECTED_HEADERS = ["序号", "来源方式", "所需数据资源名称", "数据资源来源部门"]

    def extract(self) -> ExtractionResult:
        tables = self.parser.tables
        paragraphs = self.parser.paragraphs

        title_detected = self.parser.title_detected("附件1-1", "数据需求清单", "立项环节")

        target_table: List[List[str]] = []
        table_found = False
        for table in tables:
            if table and self._looks_like_target_header(table[0]):
                target_table = table
                table_found = True
                break

        headers: List[str] = []
        records: List[Dict[str, Any]] = []
        missing_headers: List[str] = []

        if table_found and target_table:
            headers = target_table[0]
            mapping = self._detect_header_mapping(headers)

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

                serial_no = safe_get(row, mapping.get("serial_no", -1))
                if self._is_example_row(serial_no):
                    continue

                records.append(
                    {
                        "row_index": i,
                        "serial_no": serial_no,
                        "source_method": safe_get(row, mapping.get("source_method", -1)),
                        "required_data_resource_name": safe_get(
                            row, mapping.get("required_data_resource_name", -1)
                        ),
                        "data_resource_source_department": safe_get(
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

        return {
            "document_type": self.DOCUMENT_TYPE,
            "system_info": None,
            "data_resources": [],
            "records": records,
            "explain_rules": self._extract_rules_from_notes(notes) if notes_detected else {},
            "meta": {
                "title_detected": title_detected,
                "notes_detected": notes_detected,
                "missing_headers": missing_headers,
                "table_count": len(tables),
            },
        }

    def _looks_like_target_header(self, row: List[str]) -> bool:
        normalized = [normalize_header(c) for c in row]
        expected = [normalize_header(h) for h in self.EXPECTED_HEADERS]
        return normalized[: len(expected)] == expected

    def _detect_header_mapping(self, header_row: List[str]) -> Dict[str, int]:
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

    @staticmethod
    def _is_example_row(serial_text: str) -> bool:
        return normalize_text(serial_text) in {"例", "示例", "样例"}

    @staticmethod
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
