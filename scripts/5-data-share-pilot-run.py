"""
附件1-5：数据共享清单（试运行环节）数据提取脚本

文档结构：
1. 系统基本信息表（单位、系统名称、简介、上线时间、数据库等）
2. 数据资源表（数据资源名称、摘要、数据量、更新频率等）
3. 数据项明细表（字段级明细：英文字段、中文描述、类型、共享/开放类型等）
"""

from __future__ import annotations

import json
import re
import sys
import io
import zipfile
from typing import Any, Dict, List, Optional
from xml.etree import ElementTree as ET

# 在脚本开头立即设置编码，确保Windows环境下中文字符正确输出
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', newline='\n', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', newline='\n', errors='replace')


NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def normalize_text(text: str) -> str:
    # 先清理特殊空白字符和 JSON 非法控制字符
    text = text.replace("\u3000", " ").replace("\t", " ").replace("\n", " ").replace("\r", " ")
    # 清理所有控制字符（0x00-0x08, 0x0b-0x0c, 0x0e-0x1f）
    text = re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", " ", text)
    # 清理私有使用区字符（PUA，如 \ue000-\uf8ff）
    text = re.sub(r"[\ue000-\uf8ff]", "", text)
    text = text.strip()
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


def _is_empty_row(row: List[str]) -> bool:
    return not any(normalize_text(c) for c in row)


def _extract_system_info_table(rows: List[List[str]]) -> Dict[str, str]:
    """提取系统基本信息表（key-value对格式）"""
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


def _extract_data_resource_table(rows: List[List[str]]) -> Optional[Dict[str, Any]]:
    """
    提取数据资源表和数据项明细（垂直+水平混合布局）

    表结构特点（垂直+水平混合布局的单张表）：
    1. 前6行是垂直表头（2列）：第一列是字段标签，第二列是字段值
       - 数据资源名称（中文表名）
       - 数据资源名称（英文表名）
       - 数据资源摘要
       - 目前数据量
       - 数据增量（大数据量必填）
       - 数据更新频率

    2. 第7行是数据项水平表头（7列）
    3. 第8行开始是数据项明细（7列，每行一个字段）
    """
    if not rows or len(rows) < 7:
        return None

    # ========== 步骤1：提取表级基础信息（前6行）==========
    resource: Dict[str, Any] = {
        "data_items": [],
    }

    # 垂直表头字段映射
    vertical_field_mapping = {
        "中文表名": "resource_name_cn",
        "数据资源名称": "resource_name_cn",
        "英文表名": "resource_name_en",
        "数据资源摘要": "resource_summary",
        "目前数据量": "current_data_volume",
        "数据增量": "data_increment",
        "数据更新频率": "update_frequency",
    }

    for i, row in enumerate(rows[:6]):
        if len(row) >= 2:
            label = normalize_text(row[0])
            value = normalize_text(row[1])

            for cn_label, en_key in vertical_field_mapping.items():
                if cn_label in label:
                    resource[en_key] = value
                    break

    # ========== 步骤2：提取数据项表头（第7行）==========
    item_headers = rows[6] if len(rows) > 6 else []
    item_mapping: Dict[str, int] = {}

    for i, h in enumerate(item_headers):
        h_norm = normalize_header(h)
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

    # ========== 步骤3：提取数据项明细（第8行开始）==========
    for i, row in enumerate(rows[7:], start=8):
        if _is_empty_row(row):
            continue

        first_col = normalize_text(row[0]) if row else ""
        if "数据项" in first_col or "数据资源" in first_col or "中文描述" in first_col:
            continue

        data_item = {
            "data_item_en": _safe_get(row, item_mapping.get("data_item_en", -1)),
            "data_item_cn": _safe_get(row, item_mapping.get("data_item_cn", -1)),
            "data_item_type": _safe_get(row, item_mapping.get("data_item_type", -1)),
            "is_nullable": _safe_get(row, item_mapping.get("is_nullable", -1)),
            "share_type": _safe_get(row, item_mapping.get("share_type", -1)),
            "open_type": _safe_get(row, item_mapping.get("open_type", -1)),
            "remarks": _safe_get(row, item_mapping.get("remarks", -1)),
        }

        if any(data_item.values()):
            resource["data_items"].append(data_item)

    if resource.get("resource_name_cn") or resource.get("data_items"):
        return resource

    return None


def _extract_data_resource_list(rows: List[List[str]]) -> Optional[List[Dict[str, Any]]]:
    """
    提取数据资源列表（标准水平布局表格）

    表结构特点（水平布局）：
    - 第1行是表头：序号、数据资源名称、数据资源摘要、目前数据量、更新频率、数据增量、共享类型
    - 第2行开始是数据记录，每行一个资源

    返回结构：
    [
        {
            "resource_name_cn": "...",
            "resource_summary": "...",
            "current_data_volume": "...",
            "update_frequency": "...",
            "data_increment": "...",
            "share_type": "...",
        },
        ...
    ]
    """
    if not rows or len(rows) < 2:
        return None

    # 识别表头行
    header_row = rows[0]
    header_text = " ".join(header_row)

    # 检查是否是数据资源列表表
    if not any(k in header_text for k in ["数据资源名称", "数据资源", "资源名称"]):
        return None

    # 映射表头列
    column_mapping: Dict[str, int] = {}
    for i, h in enumerate(header_row):
        h_norm = normalize_header(h)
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

    # 提取数据行
    resources: List[Dict[str, Any]] = []
    for row in rows[1:]:
        if _is_empty_row(row):
            continue

        # 跳过表头重复行
        first_col = normalize_text(row[0]) if row else ""
        if "序号" in first_col or "数据资源" in first_col:
            continue

        resource: Dict[str, Any] = {
            "data_items": [],  # 数据项在单独的表中
        }

        for field, idx in column_mapping.items():
            resource[field] = _safe_get(row, idx)

        # 清理seq字段，保留资源名称
        if resource.get("resource_name_cn"):
            resources.append(resource)

    return resources if resources else None


def _extract_data_items_table(rows: List[List[str]], resource_name: str = "") -> Optional[List[Dict[str, Any]]]:
    """
    提取数据项明细表（标准水平布局）

    表结构特点：
    - 第1行是表头：序号、数据项名称、中文描述、数据类型、备注等
    - 第2行开始是数据项记录
    """
    if not rows or len(rows) < 2:
        return None

    # 识别表头
    header_row = rows[0]
    header_text = " ".join(header_row)

    # 检查是否是数据项表
    if not any(k in header_text for k in ["数据项", "中文描述", "英文字段"]):
        return None

    # 映射表头列
    column_mapping: Dict[str, int] = {}
    for i, h in enumerate(header_row):
        h_norm = normalize_header(h)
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

    # 提取数据项
    data_items: List[Dict[str, Any]] = []
    for row in rows[1:]:
        if _is_empty_row(row):
            continue

        # 跳过表头重复行
        first_col = normalize_text(row[0]) if row else ""
        if "序号" in first_col or "数据项" in first_col or "中文描述" in first_col:
            continue

        item: Dict[str, Any] = {}
        for field, idx in column_mapping.items():
            if field != "seq":
                item[field] = _safe_get(row, idx)

        if any(item.values()):
            data_items.append(item)

    return data_items if data_items else None


def extract_5_data_share_pilot_run(docx_path: str) -> Dict[str, Any]:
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

    # 标题识别
    title_text = " ".join(paragraphs[:3]) if paragraphs else ""
    title_detected = all(k in title_text for k in ["附件1-5", "数据共享清单", "试运行环节"])

    # 识别系统信息表（通常是第一张表，有"单位及科室"等字段）
    system_info: Dict[str, str] = {}
    data_resources: List[Dict[str, Any]] = []
    all_data_items: List[Dict[str, Any]] = []

    for table in tables:
        if not table:
            continue

        first_row = table[0]
        first_row_text = " ".join(first_row)

        # 判断表类型
        if "单位及科室" in first_row_text or "系统名称" in first_row_text or "联系人" in first_row_text:
            info = _extract_system_info_table(table)
            if info:
                system_info.update(info)
        elif "数据资源名称" in first_row_text:
            # 尝试垂直布局提取
            resource = _extract_data_resource_table(table)
            if resource:
                data_resources.append(resource)
            else:
                # 尝试水平布局提取（多资源列表）
                resources = _extract_data_resource_list(table)
                if resources:
                    data_resources.extend(resources)
        elif "数据项" in first_row_text or "中文描述" in first_row_text or "英文字段" in first_row_text:
            # 提取数据项表
            items = _extract_data_items_table(table)
            if items:
                all_data_items.append({
                    "table_index": len(all_data_items),
                    "items": items
                })

    # 尝试将数据项表与资源关联
    # 简化处理：按顺序将数据项表分配给资源
    for i, resource in enumerate(data_resources):
        if i < len(all_data_items):
            resource["data_items"] = all_data_items[i]["items"]

    # 统计信息
    total_data_items = sum(len(r.get("data_items", [])) for r in data_resources)

    # 取第一个资源作为主要数据资源（兼容旧格式）
    primary_resource = data_resources[0] if data_resources else None

    output: Dict[str, Any] = {
        "document_type": "5-data-share-pilot-run",
        "system_info": system_info,
        "data_resource": primary_resource,
        "data_resources": data_resources,  # 新增：多资源列表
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
    return output


def _clean_json_string(obj: Any) -> Any:
    """递归清理对象中的所有字符串，移除 JSON 非法字符"""
    if isinstance(obj, str):
        # 移除 JSON 非法控制字符（0x00-0x1f，除了允许的 0x09 tab 和 0x0a LF）
        # 同时清理 PUA 私有使用区字符
        # 注意：0x0d (CR) 也需要清理
        return re.sub(r"[\x00-\x08\x0b\x0c\x0d\x0e-\x1f\ue000-\uf8ff]", "", obj)
    elif isinstance(obj, dict):
        return {k: _clean_json_string(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_clean_json_string(item) for item in obj]
    return obj


def _validate_json_output(data: Dict) -> str:
    """安全的JSON输出，带二次验证"""
    # 第一次序列化
    json_str = json.dumps(data, ensure_ascii=False, indent=2)

    # 二次校验：重新解析JSON，确认没有数据丢失
    try:
        parsed_back = json.loads(json_str)

        # 比较原始数据和重新解析的数据的关键指标
        data_resource = data.get("data_resource") if data else None
        if data_resource and isinstance(data_resource, dict):
            data_items = data_resource.get("data_items")
            if data_items:
                original_count = len(data_items)
                parsed_resource = parsed_back.get("data_resource", {}) if parsed_back else {}
                parsed_count = len(parsed_resource.get("data_items", [])) if parsed_resource else 0

                if original_count != parsed_count:
                    raise ValueError(f"JSON输出校验失败: 原始{original_count}项，解析后{parsed_count}项")

        # 验证系统信息是否完整保留
        if data and data.get("system_info"):
            original_keys = set(data["system_info"].keys())
            parsed_keys = set(parsed_back.get("system_info", {}).keys()) if parsed_back else set()

            if original_keys != parsed_keys:
                missing_keys = original_keys - parsed_keys
                raise ValueError(f"JSON输出校验失败: 系统信息缺失字段 {missing_keys}")

    except json.JSONDecodeError as e:
        raise ValueError(f"JSON输出校验失败: 无法重新解析 {e}")

    return json_str


def main(argv: List[str]) -> int:
    if len(argv) < 2:
        print("Usage: python 5-data-share-pilot-run.py <docx_path>", file=sys.stderr)
        return 1

    try:
        result = extract_5_data_share_pilot_run(argv[1])

        # 清理结果中的所有字符串（移除 JSON 非法字符）
        result = _clean_json_string(result)

        # 使用带验证的JSON输出
        json_output = _validate_json_output(result)

        print(json_output)
        return 0

    except Exception as e:
        print(f"提取失败: {str(e)}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
