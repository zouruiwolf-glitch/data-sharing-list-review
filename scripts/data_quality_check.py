"""
数据提取质量检查脚本

用于验证提取结果的完整性和准确性，防止数据丢失或编码问题
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List


def check_extraction_quality(extracted_data: Dict) -> Dict:
    """
    检查提取数据质量

    返回质量报告：
    - overall_score: 总体质量分数 (0-100)
    - checks: 各项检查结果
    - warnings: 警告信息
    - recommendations: 改进建议
    """

    quality_report = {
        "overall_score": 100,
        "checks": [],
        "warnings": [],
        "recommendations": []
    }

    # 检查1：系统基本信息完整性
    system_info = extracted_data.get("system_info", {})
    critical_fields = ["system_name", "system_launch_time", "unit_and_department"]

    missing_critical = [f for f in critical_fields if not system_info.get(f)]
    check_system_info = {
        "name": "系统信息完整性",
        "passed": len(missing_critical) == 0,
        "details": f"关键信息缺失: {missing_critical}" if missing_critical else "所有关键字段已填写"
    }
    quality_report["checks"].append(check_system_info)

    if missing_critical:
        quality_report["warnings"].append(f"关键系统信息缺失: {missing_critical}")
        quality_report["overall_score"] -= 20

    # 检查2：数据项中文描述缺失的连续性（检测提取异常）
    data_items = extracted_data.get("data_resource", {}).get("data_items", [])
    consecutive_missing = 0
    max_consecutive = 0
    missing_fields = []

    for item in data_items:
        if not item.get("data_item_cn"):
            consecutive_missing += 1
            max_consecutive = max(max_consecutive, consecutive_missing)
            missing_fields.append(item.get("data_item_en", "未知字段"))
        else:
            consecutive_missing = 0

    # 如果连续缺失超过3个字段，可能是提取问题
    is_extraction_issue = max_consecutive > 3

    check_cn_description = {
        "name": "中文描述连续缺失检查",
        "passed": not is_extraction_issue,
        "details": f"最大连续缺失: {max_consecutive}个字段" if max_consecutive > 0 else "无缺失"
    }
    quality_report["checks"].append(check_cn_description)

    if is_extraction_issue:
        quality_report["warnings"].append(
            f"⚠️ 连续{max_consecutive}个字段缺少中文描述，可能存在提取问题，建议人工复核"
        )
        quality_report["recommendations"].append("建议重新提取或人工检查Word文档的表格结构")
        quality_report["overall_score"] -= 15
    elif missing_fields:
        quality_report["warnings"].append(f"{len(missing_fields)}个字段缺少中文描述: {missing_fields[:5]}...")
        quality_report["overall_score"] -= 5

    # 检查3：数据项数量合理性
    items_count = len(data_items)
    check_items_count = {
        "name": "数据项提取数量",
        "passed": 10 <= items_count <= 200,
        "details": f"提取了{items_count}个数据项"
    }
    quality_report["checks"].append(check_items_count)

    if items_count < 10:
        quality_report["warnings"].append(f"⚠️ 数据项数量异常少({items_count}项)，可能提取不完整")
        quality_report["recommendations"].append("检查文档中是否有多个数据资源表未识别")
        quality_report["overall_score"] -= 25
    elif items_count > 200:
        quality_report["warnings"].append(f"数据项数量异常多({items_count}项)，建议确认")
        quality_report["overall_score"] -= 5

    # 检查4：数据资源基本信息完整性
    data_resource = extracted_data.get("data_resource", {})
    resource_fields = ["resource_name_cn", "current_data_volume", "update_frequency"]
    missing_resource = [f for f in resource_fields if not data_resource.get(f)]

    check_resource_info = {
        "name": "数据资源基本信息",
        "passed": len(missing_resource) == 0,
        "details": f"缺失字段: {missing_resource}" if missing_resource else "完整"
    }
    quality_report["checks"].append(check_resource_info)

    if missing_resource:
        quality_report["warnings"].append(f"数据资源信息缺失: {missing_resource}")
        quality_report["overall_score"] -= 10

    # 检查5：元数据完整性
    meta = extracted_data.get("meta", {})
    check_meta = {
        "name": "元数据提取",
        "passed": meta.get("title_detected", False) and meta.get("table_count", 0) >= 2,
        "details": f"识别到{meta.get('table_count', 0)}张表格"
    }
    quality_report["checks"].append(check_meta)

    if not meta.get("title_detected"):
        quality_report["warnings"].append("文档标题未正确识别")
        quality_report["overall_score"] -= 5

    # 确保分数不低于0
    quality_report["overall_score"] = max(0, quality_report["overall_score"])

    return quality_report


def validate_field_values(extracted_data: Dict) -> List[Dict]:
    """
    验证字段值的合理性，发现可疑的提取结果
    """
    issues = []
    data_items = extracted_data.get("data_resource", {}).get("data_items", [])

    for item in data_items:
        field_name = item.get("data_item_en", "")

        # 检查：英文字段名存在，但中文名完全为空
        if field_name and not item.get("data_item_cn"):
            # 检查前后字段是否有中文描述
            idx = data_items.index(item)
            has_nearby_cn = False

            # 检查前后3个字段
            for offset in [-1, -2, -3, 1, 2, 3]:
                nearby_idx = idx + offset
                if 0 <= nearby_idx < len(data_items):
                    nearby_item = data_items[nearby_idx]
                    if nearby_item.get("data_item_cn"):
                        has_nearby_cn = True
                        break

            if has_nearby_cn:
                # 前后有字段有中文描述，这个字段缺失可能是真实的空值
                issues.append({
                    "type": "missing_cn_description",
                    "severity": "medium",
                    "field": field_name,
                    "row": item.get("row_index"),
                    "message": f"字段 {field_name} 缺少中文描述"
                })
            else:
                # 前后字段也没有中文描述，可能是提取问题
                issues.append({
                    "type": "suspicious_extraction",
                    "severity": "high",
                    "field": field_name,
                    "row": item.get("row_index"),
                    "message": f"⚠️ 字段 {field_name} 及相邻字段均缺少中文描述，可能存在提取异常"
                })

    return issues


def generate_quality_report_summary(quality_data: Dict) -> str:
    """生成质量报告摘要文本"""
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
    for check in quality_data["checks"]:
        status = "✓" if check["passed"] else "✗"
        summary += f"  {status} {check['name']}: {check['details']}\n"

    if quality_data["warnings"]:
        summary += "\n警告:\n"
        for warning in quality_data["warnings"]:
            summary += f"  - {warning}\n"

    if quality_data["recommendations"]:
        summary += "\n建议:\n"
        for rec in quality_data["recommendations"]:
            summary += f"  - {rec}\n"

    return summary


def main(argv: List[str]) -> int:
    """主函数：读取JSON文件并执行质量检查"""
    if len(argv) < 2:
        print("Usage: python data_quality_check.py <extracted_data.json>", file=sys.stderr)
        return 1

    try:
        # 读取提取的JSON数据
        with open(argv[1], 'r', encoding='utf-8') as f:
            extracted_data = json.load(f)

        # 执行质量检查
        quality_report = check_extraction_quality(extracted_data)

        # 执行字段值验证
        field_issues = validate_field_values(extracted_data)

        # 合并结果
        full_report = {
            "quality": quality_report,
            "field_issues": field_issues
        }

        # 输出JSON格式报告
        print(json.dumps(full_report, ensure_ascii=False, indent=2))

        # 输出摘要到stderr
        print("\n" + "="*60, file=sys.stderr)
        print(generate_quality_report_summary(quality_report), file=sys.stderr)

        if field_issues:
            print("\n字段问题:", file=sys.stderr)
            for issue in field_issues:
                if issue["severity"] == "high":
                    print(f"  ⚠️ {issue['message']}", file=sys.stderr)
                else:
                    print(f"  - {issue['message']}", file=sys.stderr)

        print("="*60, file=sys.stderr)

        return 0

    except Exception as e:
        print(f"质量检查失败: {str(e)}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))