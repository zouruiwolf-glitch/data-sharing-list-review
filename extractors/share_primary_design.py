"""
附件1-3：数据共享清单（初设环节）提取器（v3.0）
"""

from __future__ import annotations

from typing import Any, Dict, List

from core.extractor_base import BaseExtractor, ExtractionResult
from core.parser import DocxParser, is_empty_row, normalize_header, normalize_text, safe_get


class SharePrimaryDesignExtractor(BaseExtractor):
    DOCUMENT_TYPE = "3-data-share-primary-design"
    EXPECTED_HEADERS = ["序号", "数据资源名称", "数据资源摘要", "数据更新频率"]

    def extract(self) -> ExtractionResult:
        tables = self.parser.tables
        paragraphs = self.parser.paragraphs

        title_detected = self.parser.title_detected("附件1-3", "数据共享清单", "初设环节")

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
                "data_resource_name",
                "data_resource_summary",
                "data_update_frequency",
            ]
            reverse_name = {
                "serial_no": "序号",
                "data_resource_name": "数据资源名称",
                "data_resource_summary": "数据资源摘要",
                "data_update_frequency": "数据更新频率",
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
                        "data_resource_name": safe_get(row, mapping.get("data_resource_name", -1)),
                        "data_resource_summary": safe_get(row, mapping.get("data_resource_summary", -1)),
                        "data_update_frequency": safe_get(row, mapping.get("data_update_frequency", -1)),
                    }
                )

        return {
            "document_type": self.DOCUMENT_TYPE,
            "system_info": None,
            "data_resources": [],
            "records": records,
            "explain_rules": {
                "data_resource_name_definition": "填写本项目产生的数据资源名称，例如人口信息。",
                "data_resource_summary_definition": "描述资源应用场景及解决的问题。",
            },
            "meta": {
                "title_detected": title_detected,
                "table_found": table_found,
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
            elif "数据资源名称" in cell:
                mapping["data_resource_name"] = idx
            elif "数据资源摘要" in cell:
                mapping["data_resource_summary"] = idx
            elif "数据更新频率" in cell:
                mapping["data_update_frequency"] = idx
        return mapping

    @staticmethod
    def _is_example_row(serial_no: str) -> bool:
        return normalize_text(serial_no) in {"例", "示例", "样例", "...", "……"}
