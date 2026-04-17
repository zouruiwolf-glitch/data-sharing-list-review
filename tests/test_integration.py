"""
端到端集成测试：规则引擎 + 报告生成器 + 文档类型识别
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.report_generator import ReportGenerator
from core.rule_engine import RuleEngine
from review import detect_document_type


class TestDocumentDetection(unittest.TestCase):
    def test_all_types(self):
        cases = [
            ("附件1-1：数据需求清单（立项环节）.docx", "1-data-demand-project-approval"),
            ("附件1-2：数据需求清单（初设环节）.docx", "2-data-demand-primary-design"),
            ("附件1-3：数据共享清单（初设环节）.docx", "3-data-share-primary-design"),
            ("附件1-4：数据共享清单（初验环节）.docx", "4-data-share-primary-acceptance"),
            ("附件1-5：数据共享清单（试运行环节）.docx", "5-data-share-pilot-run"),
        ]
        for filename, expected_type in cases:
            _, doc_type, _ = detect_document_type(filename)
            self.assertEqual(doc_type, expected_type, f"Failed for {filename}")


class TestEndToEnd(unittest.TestCase):
    def _run_e2e(self, doc_type: str, data: dict):
        engine = RuleEngine(f"rules/{doc_type}.json")
        issues = engine.execute(data)
        gen = ReportGenerator()
        md = gen.generate(data, issues, style="government")
        self.assertIn("# 数据共享清单审核报告", md)
        self.assertIn("## 审核结论", md)
        self.assertIn("## 问题清单", md)
        return issues, md

    def test_1_project_approval(self):
        data = {
            "document_type": "1-data-demand-project-approval",
            "system_info": None,
            "data_resources": [],
            "records": [
                {"serial_no": "1", "source_method": "共享", "required_data_resource_name": "人口信息", "data_resource_source_department": ""},
                {"serial_no": "2", "source_method": "", "required_data_resource_name": "", "data_resource_source_department": "区市场监管局"},
            ],
            "explain_rules": {},
            "meta": {"title_detected": True, "notes_detected": True, "missing_headers": [], "table_count": 1},
        }
        issues, md = self._run_e2e("1-data-demand-project-approval", data)
        ids = {i.rule_id for i in issues}
        self.assertIn("1-1-2", ids)  # 来源方式必填
        self.assertIn("1-1-3", ids)  # 所需数据资源名称必填
        self.assertIn("1-1-4", ids)  # 共享方式需明确来源部门

    def test_2_primary_design_demand(self):
        data = {
            "document_type": "2-data-demand-primary-design",
            "system_info": None,
            "data_resources": [],
            "share_records": [
                {"serial_no": "1", "duty_business_item": "", "application_scenario": "test", "sharing_platform_name": "区共享平台",
                 "expected_sharing_method": "接口", "required_data_resource_name": "人口信息", "required_data_items": "姓名,身份证", "data_resource_source_department": "区公安局", "expected_data_update_frequency": "实时"},
            ],
            "collect_records": [
                {"serial_no": "1", "duty_business_item": "", "data_collection_content": "企业信息", "collection_target": "法人", "collection_method": "表单", "collected_data_items": "企业名称"},
            ],
            "explain_rules": {},
            "meta": {"title_1_detected": True, "title_2_detected": True, "paragraph_count": 2},
        }
        issues, md = self._run_e2e("2-data-demand-primary-design", data)
        ids = {i.rule_id for i in issues}
        self.assertIn("2-1-2", ids)  # 共享需求-履职业务事项必填
        self.assertIn("2-2-2", ids)  # 采集需求-履职业务事项必填

    def test_3_share_primary_design(self):
        data = {
            "document_type": "3-data-share-primary-design",
            "system_info": None,
            "data_resources": [],
            "records": [
                {"serial_no": "1", "data_resource_name": "人口信息", "data_resource_summary": "", "data_update_frequency": "每日"},
            ],
            "explain_rules": {},
            "meta": {"title_detected": True, "table_found": True, "missing_headers": [], "table_count": 1},
        }
        issues, md = self._run_e2e("3-data-share-primary-design", data)
        ids = {i.rule_id for i in issues}
        self.assertIn("3-1-3", ids)  # 数据资源摘要必填

    def test_4_primary_acceptance(self):
        data = {
            "document_type": "4-data-share-primary-acceptance",
            "system_info": None,
            "data_resources": [],
            "records": [
                {"serial_no": "1", "data_resource_category": "基础数据类", "data_resource_name": "人口信息", "data_resource_summary": "test",
                 "data_resource_tech_type": "库表", "data_item_attribute": "NAME", "data_item_type": "字符型",
                 "share_type": "有条件共享", "share_condition": "", "open_type": "无条件开放", "open_condition": "", "update_cycle": "实时"},
            ],
            "explain_rules": {},
            "meta": {"title_detected": True, "notes_detected": True, "missing_headers": [], "table_count": 1},
        }
        issues, md = self._run_e2e("4-data-share-primary-acceptance", data)
        ids = {i.rule_id for i in issues}
        self.assertIn("4-2-1", ids)  # 有条件共享需填写共享条件

    def test_5_pilot_run(self):
        data = {
            "document_type": "5-data-share-pilot-run",
            "system_info": {"system_launch_time": "2023-12", "system_name": "test"},
            "data_resources": [
                {
                    "resource_name_cn": "人口信息",
                    "resource_summary": "test",
                    "current_data_volume": "50000",
                    "update_frequency": "实时",
                    "data_increment": "日均100条",
                    "data_items": [
                        {"data_item_en": "NAME", "data_item_cn": "姓名"},
                    ],
                }
            ],
            "explain_rules": {},
            "meta": {"title_detected": True, "system_info_found": True, "data_resource_found": True, "data_resources_count": 1, "total_data_items": 1, "table_count": 2},
        }
        issues, md = self._run_e2e("5-data-share-pilot-run", data)
        ids = {i.rule_id for i in issues}
        self.assertEqual(len(ids), 0)  # 这个数据集应该全部通过


if __name__ == "__main__":
    unittest.main(verbosity=2)
