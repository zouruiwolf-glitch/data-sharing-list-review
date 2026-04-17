"""
附件1-4：数据共享清单（初验环节）提取器（v3.1）

特点：
- 表格为"资源字段 + 数据项明细"复合结构
- 明细续行会省略前置字段，需要继承上一条资源上下文
"""

from __future__ import annotations

from typing import Any, Dict, List

from core.extractor_base import BaseExtractor, ExtractionResult
from core.parser import DocxParser, is_empty_row, normalize_header, normalize_text, safe_get


class PrimaryAcceptanceExtractor(BaseExtractor):
    DOCUMENT_TYPE = "4-data-share-primary-acceptance"

    def extract(self) -> ExtractionResult:
        paragraphs = self.parser.paragraphs
        tables = self.parser.tables

        title_detected = self.parser.title_detected("附件1-4", "数据共享清单", "初验环节")

        table_found = len(tables) > 0
        headers: List[str] = []
        missing_headers: List[str] = []
        records: List[Dict[str, Any]] = []

        if table_found:
            main_rows = tables[0]
            headers = main_rows[0] if main_rows else []
            mapping = self._build_mapping(headers, main_rows[1:])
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
                if is_empty_row(row):
                    continue

                serial_no = safe_get(row, mapping.get("serial_no", -1))
                data_item_attribute = safe_get(row, mapping.get("data_item_attribute", -1))
                data_item_type = safe_get(row, mapping.get("data_item_type", -1))
                if self._is_example_or_hint_row(serial_no, data_item_attribute):
                    continue
                if not serial_no and not parent_ctx["serial_no"]:
                    continue

                current = {
                    "serial_no": serial_no or parent_ctx["serial_no"],
                    "data_resource_category": safe_get(row, mapping.get("data_resource_category", -1)) or parent_ctx["data_resource_category"],
                    "data_resource_name": safe_get(row, mapping.get("data_resource_name", -1)) or parent_ctx["data_resource_name"],
                    "data_resource_summary": safe_get(row, mapping.get("data_resource_summary", -1)) or parent_ctx["data_resource_summary"],
                    "data_resource_tech_type": safe_get(row, mapping.get("data_resource_tech_type", -1)) or parent_ctx["data_resource_tech_type"],
                    "data_item_attribute": data_item_attribute,
                    "data_item_type": data_item_type,
                    "share_type": safe_get(row, mapping.get("share_type", -1)) or parent_ctx["share_type"],
                    "share_condition": safe_get(row, mapping.get("share_condition", -1)) or parent_ctx["share_condition"],
                    "open_type": safe_get(row, mapping.get("open_type", -1)) or parent_ctx["open_type"],
                    "open_condition": safe_get(row, mapping.get("open_condition", -1)) or parent_ctx["open_condition"],
                    "update_cycle": safe_get(row, mapping.get("update_cycle", -1)) or parent_ctx["update_cycle"],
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

        return {
            "document_type": self.DOCUMENT_TYPE,
            "system_info": None,
            "data_resources": [],
            "records": records,
            "explain_rules": {
                "data_resource_category_enum": ["基础数据类", "主题数据类", "业务数据类"],
                "data_resource_tech_type_enum": ["库表", "接口"],
                "data_item_type_enum": ["字符型", "数值型", "逻辑型"],
                "share_type_enum": ["无条件共享", "有条件共享", "不予共享"],
                "open_type_enum": ["无条件开放", "有条件开放", "不予开放"],
                "condition_required_rule": "有条件/不予共享(开放)时，需提供法律法规政策依据。",
                "update_cycle_examples": ["年", "月", "周", "日", "实时更新"],
            } if notes_detected else {},
            "meta": {
                "title_detected": title_detected,
                "notes_detected": notes_detected,
                "missing_headers": missing_headers,
                "table_count": len(tables),
            },
        }

    def _build_mapping(self, headers: List[str], data_rows: List[List[str]]) -> Dict[str, int]:
        mapping: Dict[str, int] = {}
        normalized = [normalize_header(h) for h in headers]
        for i, cell in enumerate(normalized):
            if "序号" in cell:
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

        # 处理合并表头偏移
        if data_rows and "data_item_attribute" in mapping and len(data_rows[0]) > len(headers):
            base = mapping["data_item_attribute"]
            mapping["data_item_attribute"] = base
            mapping["data_item_type"] = base + 1
            mapping["share_type"] = base + 2
            mapping["share_condition"] = base + 3
            mapping["open_type"] = base + 4
            mapping["open_condition"] = base + 5
            mapping["update_cycle"] = base + 6

        return mapping

    @staticmethod
    def _is_example_or_hint_row(serial_no: str, data_item_attr: str) -> bool:
        s = normalize_text(serial_no)
        item = normalize_text(data_item_attr)
        if s in {"例", "示例", "样例", "...", "……"}:
            return True
        if "包含数据项" in item and "数据项类型" in item:
            return True
        return False
