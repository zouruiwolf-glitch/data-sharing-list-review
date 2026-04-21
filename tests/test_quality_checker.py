"""
Quality Checker 单元测试（unittest，无需 pytest 依赖）
"""

import sys
import unittest
from pathlib import Path

# 确保项目根目录在路径中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.quality_checker import (
    check_extraction_quality,
    _validate_field_issues,
    generate_summary,
)


class TestCheckExtractionQuality(unittest.TestCase):
    def test_empty_extraction(self):
        """测试空提取数据"""
        data = {}
        report = check_extraction_quality(data)
        # 缺少记录扣30分 + 标题未识别扣5分 = 65分
        self.assertEqual(report["overall_score"], 65)

    def test_complete_extraction(self):
        """测试完整提取数据"""
        data = {
            "document_type": "5-data-share-pilot-run",
            "system_info": {
                "system_name": "测试系统",
                "system_launch_time": "2023年",
                "unit_and_department": "测试部门"
            },
            "data_resources": [
                {
                    "resource_name_cn": "用户数据",
                    "current_data_volume": "1000",
                    "update_frequency": "每日",
                    "data_items": [
                        {"data_item_en": "NAME", "data_item_cn": "姓名"},
                        {"data_item_en": "AGE", "data_item_cn": "年龄"}
                    ]
                }
            ],
            "meta": {"title_detected": True, "table_count": 2}
        }
        report = check_extraction_quality(data)
        # 数据项少于10扣25分（警告说异常少）
        self.assertEqual(report["overall_score"], 75)

    def test_missing_system_info(self):
        """测试缺失关键系统信息"""
        data = {
            "document_type": "5-data-share-pilot-run",
            "system_info": {"system_name": ""},
            "data_resources": [],
            "meta": {}
        }
        report = check_extraction_quality(data)
        # 扣20分系统信息 + 30分记录 + 5分标题 = 45分
        self.assertEqual(report["overall_score"], 45)

    def test_consecutive_missing_cn(self):
        """测试连续缺失中文描述"""
        data = {
            "data_resources": [
                {
                    "data_items": [
                        {"data_item_en": "A", "data_item_cn": "名称"},
                        {"data_item_en": "B", "data_item_cn": ""},
                        {"data_item_en": "C", "data_item_cn": ""},
                        {"data_item_en": "D", "data_item_cn": ""},
                        {"data_item_en": "E", "data_item_cn": ""},
                        {"data_item_en": "F", "data_item_cn": "其他"},
                    ]
                }
            ],
            "meta": {"title_detected": True, "table_count": 1}
        }
        report = check_extraction_quality(data)
        # 4个连续缺失应触发警告
        self.assertTrue(any("连续" in w for w in report["warnings"]))

    def test_few_data_items(self):
        """测试数据项数量异常少"""
        data = {
            "data_resources": [
                {"data_items": [{"data_item_en": "A", "data_item_cn": "名称"}]}
            ],
            "meta": {"title_detected": True}
        }
        report = check_extraction_quality(data)
        self.assertTrue(any("异常少" in w for w in report["warnings"]))

    def test_many_data_items(self):
        """测试数据项数量异常多"""
        data = {
            "data_resources": [
                {"data_items": [{"data_item_en": f"F{i}", "data_item_cn": f"字段{i}"} for i in range(250)]}
            ],
            "meta": {"title_detected": True}
        }
        report = check_extraction_quality(data)
        self.assertTrue(any("异常多" in w for w in report["warnings"]))

    def test_missing_resource_fields(self):
        """测试数据资源字段缺失"""
        data = {
            "data_resources": [
                {"resource_name_cn": "", "current_data_volume": ""}
            ],
            "meta": {"title_detected": True}
        }
        report = check_extraction_quality(data)
        self.assertTrue(any("信息缺失" in w for w in report["warnings"]))


class TestValidateFieldIssues(unittest.TestCase):
    def test_no_issues(self):
        """测试无问题"""
        items = [
            {"data_item_en": "A", "data_item_cn": "名称"},
            {"data_item_en": "B", "data_item_cn": "年龄"}
        ]
        issues = _validate_field_issues(items)
        self.assertEqual(len(issues), 0)

    def test_single_missing_with_nearby_cn(self):
        """测试单个缺失但附近有中文"""
        items = [
            {"data_item_en": "A", "data_item_cn": "名称"},
            {"data_item_en": "B", "data_item_cn": ""},
            {"data_item_en": "C", "data_item_cn": "年龄"}
        ]
        issues = _validate_field_issues(items)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["severity"], "medium")

    def test_consecutive_missing_no_nearby_cn(self):
        """测试连续缺失且附近无中文"""
        items = [
            {"data_item_en": "A", "data_item_cn": ""},
            {"data_item_en": "B", "data_item_cn": ""},
            {"data_item_en": "C", "data_item_cn": ""},
            {"data_item_en": "D", "data_item_cn": ""},
        ]
        issues = _validate_field_issues(items)
        self.assertEqual(len(issues), 4)
        self.assertEqual(issues[0]["severity"], "high")


class TestGenerateSummary(unittest.TestCase):
    def test_excellent_score(self):
        """测试优秀评分"""
        data = {"overall_score": 95, "checks": [{"name": "测试", "passed": True, "details": "通过"}]}
        summary = generate_summary(data)
        self.assertIn("优秀", summary)
        self.assertIn("95/100", summary)

    def test_good_score(self):
        """测试良好评分"""
        data = {"overall_score": 75, "checks": [{"name": "测试", "passed": True, "details": "通过"}]}
        summary = generate_summary(data)
        self.assertIn("良好", summary)

    def test_medium_score(self):
        """测试一般评分"""
        data = {"overall_score": 55, "checks": [{"name": "测试", "passed": True, "details": "通过"}]}
        summary = generate_summary(data)
        self.assertIn("一般", summary)

    def test_poor_score(self):
        """测试较差评分"""
        data = {"overall_score": 40, "checks": [{"name": "测试", "passed": False, "details": "失败"}]}
        summary = generate_summary(data)
        self.assertIn("较差", summary)

    def test_with_warnings(self):
        """测试带警告"""
        data = {
            "overall_score": 90,
            "checks": [],
            "warnings": ["警告1", "警告2"]
        }
        summary = generate_summary(data)
        self.assertIn("警告1", summary)
        self.assertIn("警告2", summary)

    def test_with_recommendations(self):
        """测试带建议"""
        data = {
            "overall_score": 90,
            "checks": [],
            "recommendations": ["建议1"]
        }
        summary = generate_summary(data)
        self.assertIn("建议1", summary)


if __name__ == "__main__":
    unittest.main(verbosity=2)