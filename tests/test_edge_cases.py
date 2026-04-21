"""
边界情况测试（unittest，无需 pytest 依赖）
"""

import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

# 确保项目根目录在路径中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.parser import DocxParser
from core.rule_engine import RuleEngine


class TestCorruptedDocument(unittest.TestCase):
    def test_not_a_docx(self):
        """测试非 docx 格式文件"""
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
            f.write(b"random content not a docx")
            f.flush()
            try:
                parser = DocxParser(f.name)
                # 访问属性时触发解析
                with self.assertRaises(ValueError) as ctx:
                    parser.paragraphs
                self.assertIn("损坏", str(ctx.exception))
            finally:
                Path(f.name).unlink(missing_ok=True)

    def test_empty_file(self):
        """测试空文件"""
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
            # 空文件
            f.flush()
            try:
                parser = DocxParser(f.name)
                with self.assertRaises(ValueError):
                    parser.paragraphs
            finally:
                Path(f.name).unlink(missing_ok=True)


class TestMissingRuleFile(unittest.TestCase):
    def test_rule_file_not_found(self):
        """测试规则文件不存在"""
        with self.assertRaises(FileNotFoundError) as ctx:
            RuleEngine("/nonexistent/path/rules.json")
        self.assertIn("不存在", str(ctx.exception))


class TestMalformedRuleJson(unittest.TestCase):
    def test_invalid_json(self):
        """测试无效 JSON 格式"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            f.write("{ invalid json }")
            f.flush()
            try:
                with self.assertRaises(json.JSONDecodeError):
                    RuleEngine(f.name)
            finally:
                Path(f.name).unlink(missing_ok=True)

    def test_missing_rules_key(self):
        """测试缺少 rules 键"""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump({"document_type": "test"}, f)
            f.flush()
            try:
                engine = RuleEngine(f.name)
                # 应返回空规则列表
                self.assertEqual(len(engine.rules), 0)
            finally:
                Path(f.name).unlink(missing_ok=True)


class TestLargeDocumentPerformance(unittest.TestCase):
    def test_many_items_performance(self):
        """测试大量数据项处理性能"""
        # 创建一个包含200个数据项的模拟数据
        data = {
            "system_info": {"system_launch_time": "2023年"},
            "data_resources": [{
                "resource_name_cn": "测试资源",
                "resource_summary": "测试摘要",
                "current_data_volume": "50000",
                "update_frequency": "实时",
                "data_items": [
                    {"data_item_en": f"FIELD{i}", "data_item_cn": f"字段{i}"} for i in range(200)
                ]
            }],
            "meta": {},
        }

        engine = RuleEngine("rules/5-data-share-pilot-run.json")

        start = time.time()
        issues = engine.execute(data)
        elapsed = time.time() - start

        # 应在1秒内完成
        self.assertLess(elapsed, 1.0)
        # 应检测出问题（如数据量大需填增量）
        self.assertGreater(len(issues), 0)


class TestBoundaryValues(unittest.TestCase):
    def test_exact_threshold(self):
        """测试精确阈值边界"""
        engine_data = {
            "rules": [{
                "id": "R1", "type": "range", "field_path": "volume",
                "operator": "gt", "value": 10000, "severity": "high", "message": "必须大于10000"
            }]
        }
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(engine_data, f)
            f.flush()
            engine = RuleEngine(f.name)
            Path(f.name).unlink(missing_ok=True)

            # gt 表示必须大于阈值，等于阈值时触发问题
            self.assertEqual(len(engine.execute({"volume": "10000"})), 1)
            # 超过阈值不触发
            self.assertEqual(len(engine.execute({"volume": "10001"})), 0)

    def test_zero_data_volume(self):
        """测试数据量为零"""
        engine = RuleEngine("rules/5-data-share-pilot-run.json")
        data = {
            "system_info": {"system_launch_time": "2023年"},
            "data_resources": [{
                "current_data_volume": "0",
                "data_items": [{"data_item_en": "A", "data_item_cn": "名称"}]
            }],
            "meta": {},
        }
        issues = engine.execute(data)
        # 数据量为0应有相应警告（根据规则）
        # 注意：具体规则取决于 rules JSON 配置


class TestEmptyValues(unittest.TestCase):
    def test_all_empty_fields(self):
        """测试所有字段为空"""
        engine_data = {
            "rules": [
                {"id": "R1", "type": "required", "field_path": "name", "severity": "high", "message": "必填"},
                {"id": "R2", "type": "required", "field_path": "value", "severity": "high", "message": "必填"},
            ]
        }
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(engine_data, f)
            f.flush()
            engine = RuleEngine(f.name)
            Path(f.name).unlink(missing_ok=True)

            issues = engine.execute({"name": "", "value": "/"})
            # 空字符串和斜杠都应触发
            self.assertEqual(len(issues), 2)

    def test_null_value(self):
        """测试 null 值"""
        engine_data = {
            "rules": [{"id": "R1", "type": "required", "field_path": "name", "severity": "high", "message": "必填"}]
        }
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(engine_data, f)
            f.flush()
            engine = RuleEngine(f.name)
            Path(f.name).unlink(missing_ok=True)

            issues = engine.execute({"name": None})
            self.assertEqual(len(issues), 1)


class TestSpecialCharacters(unittest.TestCase):
    def test_json_special_chars(self):
        """测试 JSON 特殊字符"""
        from core.parser import DocxParser

        data = {
            "name": "测试\x00字符\ue000",
            "value": "正常值"
        }
        cleaned = DocxParser.to_json_safe(data)
        # 控制字符应被清理
        self.assertEqual(cleaned["name"], "测试字符")

    def test_chinese_punctuation(self):
        """测试中文标点"""
        from core.parser import normalize_header

        result = normalize_header("数据（测试）：描述")
        self.assertEqual(result, "数据(测试):描述")


if __name__ == "__main__":
    unittest.main(verbosity=2)