"""
Report Generator 单元测试（unittest，无需 pytest 依赖）
"""

import sys
import unittest
from pathlib import Path
from dataclasses import dataclass

# 确保项目根目录在路径中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.report_generator import ReportGenerator


# 模拟 Issue 类（与 rule_engine.Issue 结构一致）
@dataclass
class MockIssue:
    rule_id: str
    rule_name: str
    field_name: str
    field_path: str
    severity: str
    message: str
    suggestion: str = ""
    value: str = None
    layer: str = "L1"
    confidence: float = 1.0
    context: dict = None

    def __post_init__(self):
        if self.context is None:
            self.context = {}


class TestConclusionFromIssues(unittest.TestCase):
    def test_high_severity(self):
        """测试高优先级问题导致不通过"""
        issues = [MockIssue(rule_id="R1", rule_name="必填", field_name="字段", field_path="path", severity="high", message="不能为空")]
        result = ReportGenerator._conclusion_from_issues(issues)
        self.assertEqual(result, "❌ 不通过")

    def test_medium_severity(self):
        """测试中优先级问题导致需人工复核"""
        issues = [MockIssue(rule_id="R1", rule_name="敏感", field_name="字段", field_path="path", severity="medium", message="敏感字段")]
        result = ReportGenerator._conclusion_from_issues(issues)
        self.assertEqual(result, "⚠️ 需人工复核")

    def test_no_issues(self):
        """测试无问题时通过"""
        result = ReportGenerator._conclusion_from_issues([])
        self.assertEqual(result, "✅ 通过")

    def test_mixed_severity(self):
        """测试混合优先级时高优先级优先"""
        issues = [
            MockIssue(rule_id="R1", rule_name="必填", field_name="字段", field_path="path", severity="high", message="不能为空"),
            MockIssue(rule_id="R2", rule_name="敏感", field_name="字段", field_path="path", severity="medium", message="敏感字段"),
        ]
        result = ReportGenerator._conclusion_from_issues(issues)
        self.assertEqual(result, "❌ 不通过")

    def test_low_severity_only(self):
        """测试仅低优先级问题"""
        issues = [MockIssue(rule_id="R1", rule_name="建议", field_name="字段", field_path="path", severity="low", message="建议修改")]
        result = ReportGenerator._conclusion_from_issues(issues)
        self.assertEqual(result, "✅ 通过")


class TestQualityScore(unittest.TestCase):
    def test_full_score(self):
        """测试满分"""
        extraction = {"meta": {"title_detected": True, "system_info_found": True, "data_resource_found": True, "total_data_items": 20}}
        score = ReportGenerator._quality_score(extraction)
        self.assertEqual(score, 100)

    def test_missing_title(self):
        """测试标题缺失扣分"""
        extraction = {"meta": {"title_detected": False, "system_info_found": True, "data_resource_found": True, "total_data_items": 20}}
        score = ReportGenerator._quality_score(extraction)
        self.assertEqual(score, 90)

    def test_missing_system_info(self):
        """测试系统信息缺失扣分"""
        extraction = {"meta": {"title_detected": True, "system_info_found": False, "data_resource_found": True, "total_data_items": 20}}
        score = ReportGenerator._quality_score(extraction)
        self.assertEqual(score, 85)

    def test_no_data_items(self):
        """测试无数据项扣分"""
        extraction = {"meta": {"title_detected": True, "system_info_found": True, "data_resource_found": True, "total_data_items": 0}}
        score = ReportGenerator._quality_score(extraction)
        self.assertEqual(score, 85)

    def test_few_data_items(self):
        """测试数据项少扣分"""
        extraction = {"meta": {"title_detected": True, "system_info_found": True, "data_resource_found": True, "total_data_items": 5}}
        score = ReportGenerator._quality_score(extraction)
        self.assertEqual(score, 95)


class TestQualityLabel(unittest.TestCase):
    def test_excellent(self):
        self.assertEqual(ReportGenerator._quality_label(95), "优秀")
        self.assertEqual(ReportGenerator._quality_label(90), "优秀")

    def test_good(self):
        self.assertEqual(ReportGenerator._quality_label(89), "良好")
        self.assertEqual(ReportGenerator._quality_label(70), "良好")

    def test_medium(self):
        self.assertEqual(ReportGenerator._quality_label(69), "一般")
        self.assertEqual(ReportGenerator._quality_label(50), "一般")

    def test_poor(self):
        self.assertEqual(ReportGenerator._quality_label(49), "较差")
        self.assertEqual(ReportGenerator._quality_label(0), "较差")


class TestGroupIssues(unittest.TestCase):
    def test_grouping(self):
        """测试问题分组"""
        issues = [
            MockIssue(rule_id="R1", rule_name="高", field_name="f1", field_path="p1", severity="high", message="m1"),
            MockIssue(rule_id="R2", rule_name="中", field_name="f2", field_path="p2", severity="medium", message="m2"),
            MockIssue(rule_id="R3", rule_name="低", field_name="f3", field_path="p3", severity="low", message="m3"),
            MockIssue(rule_id="R4", rule_name="高2", field_name="f4", field_path="p4", severity="high", message="m4"),
        ]
        groups = ReportGenerator._group_issues(issues)
        self.assertEqual(len(groups["high"]), 2)
        self.assertEqual(len(groups["medium"]), 1)
        self.assertEqual(len(groups["low"]), 1)

    def test_empty(self):
        """测试空问题列表"""
        groups = ReportGenerator._group_issues([])
        self.assertEqual(len(groups["high"]), 0)
        self.assertEqual(len(groups["medium"]), 0)
        self.assertEqual(len(groups["low"]), 0)


class TestGenerateStyles(unittest.TestCase):
    def test_government_style_structure(self):
        """测试政府公文风格结构"""
        gen = ReportGenerator()
        md = gen.generate({}, [], style="government")
        self.assertIn("# 数据共享清单审核报告", md)
        self.assertIn("## 审核结论", md)
        self.assertIn("## 数据摘要", md)
        self.assertIn("## 整改指引", md)
        self.assertIn("## 审核检查项", md)

    def test_friendly_style_structure(self):
        """测试友好风格结构"""
        gen = ReportGenerator()
        md = gen.generate({}, [], style="friendly")
        self.assertIn("# 数据共享清单审核报告", md)
        self.assertIn("如有疑问，请联系数据管理科", md)

    def test_technical_style_structure(self):
        """测试技术风格结构"""
        gen = ReportGenerator()
        md = gen.generate({}, [], style="technical")
        self.assertIn("# 数据共享清单审核报告（技术版）", md)
        self.assertIn("文档类型：", md)

    def test_issue_table_technical(self):
        """测试技术风格问题表格含路径和层级"""
        issues = [MockIssue(rule_id="R1", rule_name="必填", field_name="字段", field_path="data.value", severity="high", message="不能为空", layer="L1", value="")]
        gen = ReportGenerator()
        md = gen.generate({}, issues, style="technical")
        self.assertIn("data.value", md)
        self.assertIn("L1", md)

    def test_issue_table_government(self):
        """测试政府风格问题表格不含路径"""
        issues = [MockIssue(rule_id="R1", rule_name="必填", field_name="字段", field_path="data.value", severity="high", message="不能为空")]
        gen = ReportGenerator()
        md = gen.generate({}, issues, style="government")
        # government 风格不显示路径
        self.assertIn("| R1 |", md)
        # 应不含路径列
        self.assertNotIn("| data.value |", md)

    def test_with_quality_report(self):
        """测试带质量报告"""
        quality = {"overall_score": 75, "checks": [{"name": "测试", "passed": True, "details": "通过"}]}
        gen = ReportGenerator()
        md = gen.generate({}, [], style="government", quality_report=quality)
        # 低质量时显示质量说明
        self.assertIn("提取质量评分", md)


if __name__ == "__main__":
    unittest.main(verbosity=2)