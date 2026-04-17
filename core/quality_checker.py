"""
数据提取质量检查（v3.0 平台层）

适配 v3.0 统一 schema，为 review.py 提供提取质量评估。
"""

from __future__ import annotations

from typing import Any, Dict, List


def check_extraction_quality(extraction: Dict[str, Any]) -> Dict[str, Any]:
    """
    检查提取数据质量，返回质量报告。
    """
    quality_report = {
        "overall_score": 100,
        "checks": [],
        "warnings": [],
        "recommendations": [],
        "field_issues": [],
    }

    system_info = extraction.get("system_info") or {}
    data_resources = extraction.get("data_resources") or []
    records = extraction.get("records") or []
    share_records = extraction.get("share_records") or []
    collect_records = extraction.get("collect_records") or []
    meta = extraction.get("meta") or {}

    all_records = records + share_records + collect_records
    total_data_items = sum(len(r.get("data_items", [])) for r in data_resources)

    # 检查1：系统信息完整性（仅对含 system_info 的文档类型）
    if extraction.get("document_type") == "5-data-share-pilot-run":
        critical_fields = ["system_name", "system_launch_time", "unit_and_department"]
        missing_critical = [f for f in critical_fields if not system_info.get(f)]
        check_system_info = {
            "name": "系统信息完整性",
            "passed": len(missing_critical) == 0,
            "details": f"关键信息缺失: {missing_critical}" if missing_critical else "所有关键字段已填写",
        }
        quality_report["checks"].append(check_system_info)
        if missing_critical:
            quality_report["warnings"].append(f"关键系统信息缺失: {missing_critical}")
            quality_report["overall_score"] -= 20

    # 检查2：记录数量合理性
    total_records = len(all_records)
    if data_resources:
        total_records += len(data_resources)

    check_record_count = {
        "name": "记录提取数量",
        "passed": total_records > 0,
        "details": f"提取了{total_records}条记录"
    }
    quality_report["checks"].append(check_record_count)
    if total_records == 0:
        quality_report["warnings"].append("⚠️ 未提取到任何记录，可能文档结构识别失败")
        quality_report["recommendations"].append("建议检查文档是否为标准模板格式")
        quality_report["overall_score"] -= 30

    # 检查3：数据项中文描述连续缺失（检测提取异常）
    if total_data_items > 0:
        all_items: List[Dict[str, Any]] = []
        for r in data_resources:
            all_items.extend(r.get("data_items", []))

        consecutive_missing = 0
        max_consecutive = 0
        missing_fields = []

        for item in all_items:
            if not item.get("data_item_cn"):
                consecutive_missing += 1
                max_consecutive = max(max_consecutive, consecutive_missing)
                missing_fields.append(item.get("data_item_en", "未知字段"))
            else:
                consecutive_missing = 0

        is_extraction_issue = max_consecutive > 3
        check_cn = {
            "name": "中文描述连续缺失检查",
            "passed": not is_extraction_issue,
            "details": f"最大连续缺失: {max_consecutive}个字段" if max_consecutive > 0 else "无缺失",
        }
        quality_report["checks"].append(check_cn)

        if is_extraction_issue:
            quality_report["warnings"].append(
                f"⚠️ 连续{max_consecutive}个字段缺少中文描述，可能存在提取问题"
            )
            quality_report["recommendations"].append("建议重新提取或人工检查Word文档的表格结构")
            quality_report["overall_score"] -= 15
        elif missing_fields:
            quality_report["warnings"].append(f"{len(missing_fields)}个字段缺少中文描述")
            quality_report["overall_score"] -= 5

        # 字段值验证：相邻缺失判断
        quality_report["field_issues"] = _validate_field_issues(all_items)

    # 检查4：数据项数量合理性
    if total_data_items > 0:
        check_items_count = {
            "name": "数据项提取数量",
            "passed": 10 <= total_data_items <= 200,
            "details": f"提取了{total_data_items}个数据项",
        }
        quality_report["checks"].append(check_items_count)
        if total_data_items < 10:
            quality_report["warnings"].append(f"⚠️ 数据项数量异常少({total_data_items}项)")
            quality_report["recommendations"].append("检查文档中是否有多个数据资源表未识别")
            quality_report["overall_score"] -= 25
        elif total_data_items > 200:
            quality_report["warnings"].append(f"数据项数量异常多({total_data_items}项)")
            quality_report["overall_score"] -= 5

    # 检查5：数据资源基本信息完整性
    if data_resources:
        resource_fields = ["resource_name_cn", "current_data_volume", "update_frequency"]
        for idx, res in enumerate(data_resources):
            missing_res = [f for f in resource_fields if not res.get(f)]
            if missing_res:
                check_res = {
                    "name": f"数据资源{idx + 1}基本信息",
                    "passed": False,
                    "details": f"缺失字段: {missing_res}",
                }
                quality_report["checks"].append(check_res)
                quality_report["warnings"].append(f"数据资源{idx + 1}信息缺失: {missing_res}")
                quality_report["overall_score"] -= 10

    # 检查6：元数据完整性
    table_count = meta.get("table_count", 0)
    check_meta = {
        "name": "元数据提取",
        "passed": meta.get("title_detected", False) and table_count >= 1,
        "details": f"标题识别: {'是' if meta.get('title_detected') else '否'}, 表格数: {table_count}",
    }
    quality_report["checks"].append(check_meta)
    if not meta.get("title_detected"):
        quality_report["warnings"].append("文档标题未正确识别")
        quality_report["overall_score"] -= 5

    quality_report["overall_score"] = max(0, quality_report["overall_score"])
    return quality_report


def _validate_field_issues(data_items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """验证字段值的合理性，发现可疑的提取结果。"""
    issues: List[Dict[str, Any]] = []
    for idx, item in enumerate(data_items):
        field_name = item.get("data_item_en", "")
        if field_name and not item.get("data_item_cn"):
            has_nearby_cn = False
            for offset in [-1, -2, -3, 1, 2, 3]:
                nearby_idx = idx + offset
                if 0 <= nearby_idx < len(data_items):
                    if data_items[nearby_idx].get("data_item_cn"):
                        has_nearby_cn = True
                        break
            if has_nearby_cn:
                issues.append({
                    "type": "missing_cn_description",
                    "severity": "medium",
                    "field": field_name,
                    "message": f"字段 {field_name} 缺少中文描述",
                })
            else:
                issues.append({
                    "type": "suspicious_extraction",
                    "severity": "high",
                    "field": field_name,
                    "message": f"⚠️ 字段 {field_name} 及相邻字段均缺少中文描述，可能存在提取异常",
                })
    return issues


def generate_summary(quality_data: Dict[str, Any]) -> str:
    """生成质量报告摘要文本。"""
    score = quality_data["overall_score"]
    if score >= 90:
        level = "优秀"
        emoji = "✅"
    elif score >= 70:
        level = "良好"
        emoji = "✓"
    elif score >= 50:
        level = "一般"
        emoji = "⚠️"
    else:
        level = "较差"
        emoji = "❌"

    summary = f"{emoji} 数据提取质量: {level} (分数: {score}/100)\n\n"
    summary += "检查项:\n"
    for check in quality_data.get("checks", []):
        status = "✓" if check["passed"] else "✗"
        summary += f"  {status} {check['name']}: {check['details']}\n"

    warnings = quality_data.get("warnings", [])
    if warnings:
        summary += "\n警告:\n"
        for w in warnings:
            summary += f"  - {w}\n"

    recommendations = quality_data.get("recommendations", [])
    if recommendations:
        summary += "\n建议:\n"
        for r in recommendations:
            summary += f"  - {r}\n"

    return summary
