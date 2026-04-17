"""
LLM 客户端与规则引擎集成测试（L2/L3 层）
"""

import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import unittest

from core.llm_client import MockLLMClient
from core.rule_engine import RuleEngine


def _make_engine_with_llm(rules_data: dict, llm_client=None):
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", encoding="utf-8", delete=False) as f:
        json.dump(rules_data, f, ensure_ascii=False)
        path = f.name
    engine = RuleEngine(path, llm_client=llm_client)
    Path(path).unlink(missing_ok=True)
    return engine


class TestL2WithLLM(unittest.TestCase):
    def test_sensitive_keyword_with_llm(self):
        engine = _make_engine_with_llm({
            "rules": [{
                "id": "L2-01", "name": "敏感字段识别", "layer": "L2", "type": "sensitive_keyword",
                "field_path": "items[].name",
                "keywords": ["ID_CARD"],
                "severity": "medium", "message": "敏感"
            }]
        }, llm_client=MockLLMClient())

        issues = engine.execute({"items": [{"name": "user_id_card"}]})
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].layer, "L2")
        self.assertEqual(issues[0].rule_id, "L2-01")

    def test_sensitive_keyword_without_llm(self):
        engine = _make_engine_with_llm({
            "rules": [{
                "id": "L2-01", "name": "敏感字段识别", "layer": "L2", "type": "sensitive_keyword",
                "field_path": "items[].name",
                "keywords": ["ID_CARD"],
                "severity": "medium", "message": "敏感"
            }]
        }, llm_client=None)

        issues = engine.execute({"items": [{"name": "user_id_card"}]})
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].layer, "L2")
        self.assertEqual(issues[0].confidence, 0.8)


class TestL3WithLLM(unittest.TestCase):
    def test_semantic_check_with_llm(self):
        engine = _make_engine_with_llm({
            "rules": [{
                "id": "L3-01", "name": "业务无关表识别", "layer": "L3", "type": "semantic_check",
                "field_path": "tables[].name",
                "prompt": "判断是否为业务无关表",
                "severity": "medium", "message": "疑似业务无关表"
            }]
        }, llm_client=MockLLMClient())

        issues = engine.execute({"tables": [{"name": "sys_config"}]})
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].layer, "L3")

    def test_semantic_check_without_llm(self):
        engine = _make_engine_with_llm({
            "rules": [{
                "id": "L3-01", "name": "业务无关表识别", "layer": "L3", "type": "semantic_check",
                "field_path": "tables[].name",
                "prompt": "判断是否为业务无关表",
                "severity": "medium", "message": "疑似业务无关表"
            }]
        }, llm_client=None)

        issues = engine.execute({"tables": [{"name": "sys_config"}]})
        self.assertEqual(len(issues), 0)  # 无 LLM 时 L3 跳过


class TestRealRulesWithMockLLM(unittest.TestCase):
    def test_5_pilot_run_l2_l3(self):
        engine = RuleEngine("rules/5-data-share-pilot-run.json", llm_client=MockLLMClient())
        data = {
            "system_info": {"system_launch_time": "2023-12", "system_name": "test"},
            "data_resources": [
                {
                    "resource_name_cn": "sys_log",
                    "resource_summary": "test",
                    "current_data_volume": "100",
                    "update_frequency": "每日",
                    "data_increment": "日均10条",
                    "data_items": [
                        {"data_item_en": "ID_CARD", "data_item_cn": "身份证号"},
                    ],
                }
            ],
            "meta": {},
        }
        issues = engine.execute(data)
        ids = {i.rule_id for i in issues}
        self.assertIn("5-1-2-5", ids)   # L2 敏感字段
        self.assertIn("5-1-3-1", ids)   # L3 业务无关表


if __name__ == "__main__":
    unittest.main(verbosity=2)
