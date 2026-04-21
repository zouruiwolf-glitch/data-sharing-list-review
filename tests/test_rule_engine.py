"""
规则引擎单元测试（unittest，无需 pytest 依赖）
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

# 确保项目根目录在路径中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.rule_engine import RuleEngine


def _make_engine(rules_data: dict) -> RuleEngine:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", encoding="utf-8", delete=False) as f:
        json.dump(rules_data, f, ensure_ascii=False)
        path = f.name
    engine = RuleEngine(path)
    Path(path).unlink(missing_ok=True)
    return engine


class TestL1Required(unittest.TestCase):
    def test_pass(self):
        engine = _make_engine({
            "rules": [{"id": "R1", "name": "必填", "type": "required", "field_path": "name", "severity": "high", "message": "不能为空"}]
        })
        self.assertEqual(len(engine.execute({"name": "test"})), 0)

    def test_fail_empty(self):
        engine = _make_engine({
            "rules": [{"id": "R1", "name": "必填", "type": "required", "field_path": "name", "severity": "high", "message": "不能为空"}]
        })
        issues = engine.execute({"name": ""})
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].rule_id, "R1")

    def test_fail_slash(self):
        engine = _make_engine({
            "rules": [{"id": "R1", "name": "必填", "type": "required", "field_path": "launch_time", "severity": "high", "message": "必填"}]
        })
        issues = engine.execute({"launch_time": "/"})
        self.assertEqual(len(issues), 1)


class TestL1ConditionalRequired(unittest.TestCase):
    def test_pass(self):
        engine = _make_engine({
            "rules": [{
                "id": "R2", "name": "大数据量必填", "type": "conditional_required",
                "field_path": "increment",
                "conditions": [{"field_path": "volume", "operator": "gt", "value": 10000}],
                "severity": "high", "message": "必填"
            }]
        })
        self.assertEqual(len(engine.execute({"volume": "5000", "increment": ""})), 0)

    def test_fail(self):
        engine = _make_engine({
            "rules": [{
                "id": "R2", "name": "大数据量必填", "type": "conditional_required",
                "field_path": "increment",
                "conditions": [{"field_path": "volume", "operator": "gt", "value": 10000}],
                "severity": "high", "message": "必填"
            }]
        })
        issues = engine.execute({"volume": "50000", "increment": ""})
        self.assertEqual(len(issues), 1)

    def test_exception(self):
        engine = _make_engine({
            "rules": [{
                "id": "R2", "name": "大数据量必填", "type": "conditional_required",
                "field_path": "increment",
                "conditions": [{"field_path": "volume", "operator": "gt", "value": 10000}],
                "exception": {"field_path": "update", "operator": "eq", "value": "全量更新"},
                "severity": "high", "message": "必填"
            }]
        })
        self.assertEqual(len(engine.execute({"volume": "50000", "increment": "", "update": "全量更新"})), 0)


class TestL1ItemRequired(unittest.TestCase):
    def test_item_required(self):
        engine = _make_engine({
            "rules": [{
                "id": "R3", "name": "中文描述必填", "type": "item_required",
                "field_path": "items[].cn",
                "severity": "high", "message": "不能为空"
            }]
        })
        issues = engine.execute({"items": [{"cn": "姓名"}, {"cn": ""}, {"cn": "电话"}]})
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].value, "")


class TestL1Regex(unittest.TestCase):
    def test_pass(self):
        engine = _make_engine({
            "rules": [{"id": "R4", "name": "长度", "type": "regex", "field_path": "name", "pattern": r"^.{1,10}$", "severity": "medium", "message": "超长"}]
        })
        self.assertEqual(len(engine.execute({"name": "short"})), 0)

    def test_fail(self):
        engine = _make_engine({
            "rules": [{"id": "R4", "name": "长度", "type": "regex", "field_path": "name", "pattern": r"^.{1,10}$", "severity": "medium", "message": "超长"}]
        })
        issues = engine.execute({"name": "a" * 20})
        self.assertEqual(len(issues), 1)


class TestL1Enum(unittest.TestCase):
    def test_pass(self):
        engine = _make_engine({
            "rules": [{"id": "R5", "name": "枚举", "type": "enum", "field_path": "type", "values": ["A", "B"], "severity": "high", "message": "错误"}]
        })
        self.assertEqual(len(engine.execute({"type": "A"})), 0)

    def test_fail(self):
        engine = _make_engine({
            "rules": [{"id": "R5", "name": "枚举", "type": "enum", "field_path": "type", "values": ["A", "B"], "severity": "high", "message": "错误"}]
        })
        issues = engine.execute({"type": "C"})
        self.assertEqual(len(issues), 1)


class TestL1Range(unittest.TestCase):
    def test_gt(self):
        engine = _make_engine({
            "rules": [{"id": "R6", "name": "范围", "type": "range", "field_path": "num", "operator": "gt", "value": 10, "severity": "high", "message": "太小"}]
        })
        self.assertEqual(len(engine.execute({"num": "15"})), 0)
        self.assertEqual(len(engine.execute({"num": "5"})), 1)

    def test_gte(self):
        engine = _make_engine({
            "rules": [{"id": "R6", "name": "非负", "type": "range", "field_path": "num", "operator": "gte", "value": 0, "severity": "high", "message": "负数"}]
        })
        self.assertEqual(len(engine.execute({"num": "-1"})), 1)
        self.assertEqual(len(engine.execute({"num": "0"})), 0)

    def test_lt(self):
        engine = _make_engine({
            "rules": [{"id": "R6", "name": "上限", "type": "range", "field_path": "num", "operator": "lt", "value": 100, "severity": "high", "message": "太大"}]
        })
        self.assertEqual(len(engine.execute({"num": "50"})), 0)
        self.assertEqual(len(engine.execute({"num": "100"})), 1)

    def test_lte(self):
        engine = _make_engine({
            "rules": [{"id": "R6", "name": "上限", "type": "range", "field_path": "num", "operator": "lte", "value": 100, "severity": "high", "message": "太大"}]
        })
        self.assertEqual(len(engine.execute({"num": "100"})), 0)
        self.assertEqual(len(engine.execute({"num": "101"})), 1)

    def test_eq(self):
        engine = _make_engine({
            "rules": [{"id": "R6", "name": "等于", "type": "range", "field_path": "num", "operator": "eq", "value": 10, "severity": "high", "message": "不等于10"}]
        })
        self.assertEqual(len(engine.execute({"num": "10"})), 0)
        self.assertEqual(len(engine.execute({"num": "11"})), 1)

    def test_ne(self):
        engine = _make_engine({
            "rules": [{"id": "R6", "name": "不等于", "type": "range", "field_path": "num", "operator": "ne", "value": 10, "severity": "high", "message": "等于10"}]
        })
        self.assertEqual(len(engine.execute({"num": "11"})), 0)
        # 修复 bug 后应返回 1 个 issue（之前 bug 会返回 2 个）
        issues = engine.execute({"num": "10"})
        self.assertEqual(len(issues), 1)


class TestL1Format(unittest.TestCase):
    def test_not_pure_number(self):
        engine = _make_engine({
            "rules": [{"id": "R7", "name": "格式", "type": "format", "field_path": "inc", "format": "not_pure_number", "severity": "medium", "message": "错误"}]
        })
        self.assertEqual(len(engine.execute({"inc": "日均30条"})), 0)
        self.assertEqual(len(engine.execute({"inc": "12345"})), 1)

    def test_positive_integer(self):
        engine = _make_engine({
            "rules": [{"id": "R7", "name": "格式", "type": "format", "field_path": "vol", "format": "positive_integer", "severity": "medium", "message": "错误"}]
        })
        self.assertEqual(len(engine.execute({"vol": "100"})), 0)
        self.assertEqual(len(engine.execute({"vol": "abc"})), 1)

    def test_not_only_slash(self):
        engine = _make_engine({
            "rules": [{"id": "R7", "name": "格式", "type": "format", "field_path": "time", "format": "not_only_slash", "severity": "medium", "message": "错误"}]
        })
        self.assertEqual(len(engine.execute({"time": "2023"})), 0)
        self.assertEqual(len(engine.execute({"time": "/"})), 1)


class TestL1ConditionalFormat(unittest.TestCase):
    def test_conditional_format(self):
        engine = _make_engine({
            "rules": [{
                "id": "R8", "name": "条件格式", "type": "conditional_format",
                "field_path": "inc",
                "format": "not_pure_number",
                "conditions": [{"field_path": "volume", "operator": "gt", "value": 0}],
                "severity": "medium", "message": "错误"
            }]
        })
        self.assertEqual(len(engine.execute({"volume": "0", "inc": "123"})), 0)
        self.assertEqual(len(engine.execute({"volume": "100", "inc": "123"})), 1)


class TestL1NotEqual(unittest.TestCase):
    def test_pass(self):
        engine = _make_engine({
            "rules": [{"id": "R9", "name": "不等", "type": "not_equal", "field_path": "cn", "compare_path": "en", "severity": "high", "message": "错误"}]
        })
        self.assertEqual(len(engine.execute({"cn": "姓名", "en": "NAME"})), 0)

    def test_fail(self):
        engine = _make_engine({
            "rules": [{"id": "R9", "name": "不等", "type": "not_equal", "field_path": "cn", "compare_path": "en", "severity": "high", "message": "错误"}]
        })
        issues = engine.execute({"cn": "NAME", "en": "NAME"})
        self.assertEqual(len(issues), 1)


class TestL2SensitiveKeyword(unittest.TestCase):
    def test_hit(self):
        engine = _make_engine({
            "rules": [{
                "id": "R10", "name": "敏感词", "layer": "L2", "type": "sensitive_keyword",
                "field_path": "field_name",
                "keywords": ["ID_CARD", "PHONE"],
                "severity": "medium", "message": "敏感"
            }]
        })
        issues = engine.execute({"field_name": "user_id_card"})
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].layer, "L2")

    def test_miss(self):
        engine = _make_engine({
            "rules": [{
                "id": "R10", "name": "敏感词", "layer": "L2", "type": "sensitive_keyword",
                "field_path": "field_name",
                "keywords": ["ID_CARD"],
                "severity": "medium", "message": "敏感"
            }]
        })
        self.assertEqual(len(engine.execute({"field_name": "name"})), 0)


class TestRealRules(unittest.TestCase):
    def test_load(self):
        engine = RuleEngine("rules/5-data-share-pilot-run.json")
        self.assertGreater(len(engine.rules), 10)

    def test_execution(self):
        engine = RuleEngine("rules/5-data-share-pilot-run.json")
        data = {
            "system_info": {"system_launch_time": "", "system_name": "test"},
            "data_resources": [{
                "resource_name_cn": "t" * 150,
                "resource_summary": "",
                "current_data_volume": "50000",
                "update_frequency": "实时",
                "data_increment": "12345",
                "data_items": [
                    {"data_item_en": "NAME", "data_item_cn": "NAME"},
                ]
            }],
            "meta": {},
        }
        issues = engine.execute(data)
        ids = {i.rule_id for i in issues}
        self.assertIn("5-1-1-1", ids)
        self.assertIn("5-1-2-2", ids)
        self.assertIn("5-1-2-3a", ids)
        self.assertIn("5-1-2-7a", ids)


if __name__ == "__main__":
    unittest.main(verbosity=2)
