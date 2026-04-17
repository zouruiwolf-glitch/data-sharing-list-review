"""
附件1-5：数据共享清单（试运行环节）提取器（v3.1）

复用并整理了 scripts/5-data-share-pilot-run.py 的提取逻辑，
适配 BaseExtractor + DocxParser 架构。
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.extractor_base import BaseExtractor, ExtractionResult
from core.parser import DocxParser, is_empty_row, normalize_text, safe_get


class PilotRunExtractor(BaseExtractor):
    DOCUMENT_TYPE = "5-data-share-pilot-run"

    def extract(self) -> ExtractionResult:
        tables = self.parser.tables
        paragraphs = self.parser.paragraphs

        title_detected = self.parser.title_detected("附件1-5", "数据共享清单", "试运行环节")

        system_info: Dict[str, str] = {}
        data_resources: List[Dict[str, Any]] = []
        all_data_items: List[Dict[str, Any]] = []

        for table in tables:
            if not table:
                continue

            first_row_text = " ".join(table[0])

            if any(k in first_row_text for k in ["单位及科室", "系统名称", "联系人"]):
                info = self._extract_system_info(table)
                if info:
                    system_info.update(info)
            elif "数据资源名称" in first_row_text:
                resource = self._extract_data_resource(table)
                if resource:
                    data_resources.append(resource)
                else:
                    resources = self._extract_data_resource_list(table)
                    if resources:
                        data_resources.extend(resources)
            elif any(k in first_row_text for k in ["数据项", "中文描述", "英文字段"]):
                items = self._extract_data_items(table)
                if items:
                    all_data_items.append({"table_index": len(all_data_items), "items": items})

        # 按顺序将数据项表分配给资源
        for i, resource in enumerate(data_resources):
            if i < len(all_data_items):
                resource["data_items"] = all_data_items[i]["items"]

        total_data_items = sum(len(r.get("data_items", [])) for r in data_resources)
        primary_resource = data_resources[0] if data_resources else None

        # 保持向后兼容：同时提供 data_resource（主资源）和 data_resources（全量）
        # 为了统一 schema，我们将 primary_resource 也放入 data_resources
        # 如果 data_resources 为空，则 system_info 等元数据仍保留
        result: ExtractionResult = {
            "document_type": self.DOCUMENT_TYPE,
            "system_info": system_info or None,
            "data_resources": data_resources,
            "explain_rules": {
                "data_volume_threshold": 10000,
                "data_increment_required_for_large": True,
                "data_item_cn_required": True,
                "share_type_enum": ["无条件共享", "有条件共享", "不予共享"],
                "open_type_enum": ["无条件开放", "有条件开放", "不开放"],
                "high_frequency_fields": ["系统上线时间", "数据资源摘要", "目前数据量", "数据项（中文描述）"],
            },
            "meta": {
                "title_detected": title_detected,
                "system_info_found": bool(system_info),
                "data_resource_found": bool(primary_resource),
                "data_resources_count": len(data_resources),
                "total_data_items": total_data_items,
                "table_count": len(tables),
            },
        }
        return result

    # ------------------------------------------------------------------
    # 系统信息表提取
    # ------------------------------------------------------------------
    def _extract_system_info(self, rows: List[List[str]]) -> Dict[str, str]:
        info: Dict[str, str] = {}
        key_mapping = {
            "单位及科室": "unit_and_department",
            "联系人及联系电话": "contact_and_phone",
            "联系人": "contact",
            "联系电话": "contact_phone",
            "系统名称": "system_name",
            "系统简介": "system_introduction",
            "上线时间": "system_launch_time",
            "开发公司及联系人、联系电话": "developer_and_contact",
            "系统采用的数据库": "database_type",
            "数据提供方式": "data_provision_method",
            "数据库信息": "database_info",
            "备注": "remarks",
        }
        for row in rows:
            if len(row) >= 2:
                key = normalize_text(row[0])
                value = normalize_text(row[1])
                for cn_key, en_key in key_mapping.items():
                    if cn_key in key:
                        info[en_key] = value
                        break
        return info

    # ------------------------------------------------------------------
    # 垂直+水平混合布局：单资源表（含数据项明细）
    # ------------------------------------------------------------------
    def _extract_data_resource(self, rows: List[List[str]]) -> Optional[Dict[str, Any]]:
        if not rows or len(rows) < 7:
            return None

        resource: Dict[str, Any] = {"data_items": []}
        vertical_field_mapping = {
            "中文表名": "resource_name_cn",
            "数据资源名称": "resource_name_cn",
            "英文表名": "resource_name_en",
            "数据资源摘要": "resource_summary",
            "目前数据量": "current_data_volume",
            "数据增量": "data_increment",
            "数据更新频率": "update_frequency",
        }

        for row in rows[:6]:
            if len(row) >= 2:
                label = normalize_text(row[0])
                value = normalize_text(row[1])
                for cn_label, en_key in vertical_field_mapping.items():
                    if cn_label in label:
                        resource[en_key] = value
                        break

        item_headers = rows[6] if len(rows) > 6 else []
        item_mapping: Dict[str, int] = {}
        for i, h in enumerate(item_headers):
            h_norm = normalize_text(h).replace("（", "(").replace("）", ")").replace("：", ":")
            if "英文字段" in h_norm or ("数据项" in h_norm and "英文" in h_norm):
                item_mapping["data_item_en"] = i
            elif "中文描述" in h_norm or ("数据项" in h_norm and "中文" in h_norm):
                item_mapping["data_item_cn"] = i
            elif "数据项类型及长度" in h_norm:
                item_mapping["data_item_type"] = i
            elif "是否允许空" in h_norm:
                item_mapping["is_nullable"] = i
            elif "共享类型" in h_norm:
                item_mapping["share_type"] = i
            elif "开放类型" in h_norm:
                item_mapping["open_type"] = i
            elif "备注" in h_norm:
                item_mapping["remarks"] = i

        for i, row in enumerate(rows[7:], start=8):
            if is_empty_row(row):
                continue
            first_col = normalize_text(row[0]) if row else ""
            if any(k in first_col for k in ["数据项", "数据资源", "中文描述"]):
                continue

            item = {
                "data_item_en": safe_get(row, item_mapping.get("data_item_en", -1)),
                "data_item_cn": safe_get(row, item_mapping.get("data_item_cn", -1)),
                "data_item_type": safe_get(row, item_mapping.get("data_item_type", -1)),
                "is_nullable": safe_get(row, item_mapping.get("is_nullable", -1)),
                "share_type": safe_get(row, item_mapping.get("share_type", -1)),
                "open_type": safe_get(row, item_mapping.get("open_type", -1)),
                "remarks": safe_get(row, item_mapping.get("remarks", -1)),
            }
            if any(item.values()):
                resource["data_items"].append(item)

        if resource.get("resource_name_cn") or resource.get("data_items"):
            return resource
        return None

    # ------------------------------------------------------------------
    # 水平布局：多资源列表
    # ------------------------------------------------------------------
    def _extract_data_resource_list(self, rows: List[List[str]]) -> Optional[List[Dict[str, Any]]]:
        if not rows or len(rows) < 2:
            return None

        header_row = rows[0]
        header_text = " ".join(header_row)
        if not any(k in header_text for k in ["数据资源名称", "数据资源", "资源名称"]):
            return None

        column_mapping: Dict[str, int] = {}
        for i, h in enumerate(header_row):
            h_norm = normalize_text(h).replace("（", "(").replace("）", ")").replace("：", ":")
            if any(k in h_norm for k in ["序号", "编号"]):
                column_mapping["seq"] = i
            elif any(k in h_norm for k in ["数据资源名称", "资源名称"]):
                column_mapping["resource_name_cn"] = i
            elif any(k in h_norm for k in ["数据资源摘要", "摘要"]):
                column_mapping["resource_summary"] = i
            elif any(k in h_norm for k in ["目前数据量", "数据量"]):
                column_mapping["current_data_volume"] = i
            elif any(k in h_norm for k in ["更新频率", "频率"]):
                column_mapping["update_frequency"] = i
            elif any(k in h_norm for k in ["数据增量", "增量"]):
                column_mapping["data_increment"] = i
            elif any(k in h_norm for k in ["共享类型", "共享"]):
                column_mapping["share_type"] = i

        if "resource_name_cn" not in column_mapping:
            return None

        resources: List[Dict[str, Any]] = []
        for row in rows[1:]:
            if is_empty_row(row):
                continue
            first_col = normalize_text(row[0]) if row else ""
            if any(k in first_col for k in ["序号", "数据资源"]):
                continue

            resource: Dict[str, Any] = {"data_items": []}
            for field, idx in column_mapping.items():
                resource[field] = safe_get(row, idx)

            if resource.get("resource_name_cn"):
                resources.append(resource)

        return resources if resources else None

    # ------------------------------------------------------------------
    # 水平布局：数据项明细表
    # ------------------------------------------------------------------
    def _extract_data_items(self, rows: List[List[str]]) -> Optional[List[Dict[str, Any]]]:
        if not rows or len(rows) < 2:
            return None

        header_row = rows[0]
        header_text = " ".join(header_row)
        if not any(k in header_text for k in ["数据项", "中文描述", "英文字段"]):
            return None

        column_mapping: Dict[str, int] = {}
        for i, h in enumerate(header_row):
            h_norm = normalize_text(h).replace("（", "(").replace("）", ")").replace("：", ":")
            if any(k in h_norm for k in ["序号", "编号"]):
                column_mapping["seq"] = i
            elif any(k in h_norm for k in ["数据项名称", "英文字段", "英文名"]):
                column_mapping["data_item_en"] = i
            elif any(k in h_norm for k in ["中文描述", "中文名"]):
                column_mapping["data_item_cn"] = i
            elif any(k in h_norm for k in ["数据类型", "类型"]):
                column_mapping["data_item_type"] = i
            elif "备注" in h_norm:
                column_mapping["remarks"] = i

        if "data_item_en" not in column_mapping and "data_item_cn" not in column_mapping:
            return None

        data_items: List[Dict[str, Any]] = []
        for row in rows[1:]:
            if is_empty_row(row):
                continue
            first_col = normalize_text(row[0]) if row else ""
            if any(k in first_col for k in ["序号", "数据项", "中文描述"]):
                continue

            item: Dict[str, Any] = {}
            for field, idx in column_mapping.items():
                if field != "seq":
                    item[field] = safe_get(row, idx)

            if any(item.values()):
                data_items.append(item)

        return data_items if data_items else None
