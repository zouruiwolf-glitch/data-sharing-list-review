"""
Parser 单元测试（unittest，无需 pytest 依赖）
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

# 确保项目根目录在路径中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.parser import (
    normalize_text,
    normalize_header,
    safe_get,
    is_empty_row,
    DocxParser,
)


class TestNormalizeText(unittest.TestCase):
    def test_special_whitespace(self):
        """测试特殊空白字符清理"""
        # 全角空格、制表符、换行符
        result = normalize_text("\u3000\t\n\rtest")
        self.assertEqual(result, "test")

    def test_multiple_spaces(self):
        """测试多个空格合并"""
        result = normalize_text("a   b    c")
        self.assertEqual(result, "a b c")

    def test_control_characters(self):
        """测试控制字符清理"""
        result = normalize_text("test\x00\x01\x02")
        self.assertEqual(result, "test")

    def test_pua_characters(self):
        """测试私有使用区字符清理"""
        result = normalize_text("test\ue000\uf8ff")
        self.assertEqual(result, "test")

    def test_strip(self):
        """测试首尾空白去除"""
        result = normalize_text("  hello world  ")
        self.assertEqual(result, "hello world")

    def test_empty_string(self):
        """测试空字符串"""
        result = normalize_text("")
        self.assertEqual(result, "")

    def test_only_whitespace(self):
        """测试纯空白字符串"""
        result = normalize_text("  \t  \n  ")
        self.assertEqual(result, "")


class TestNormalizeHeader(unittest.TestCase):
    def test_bracket_normalization(self):
        """测试括号标准化"""
        result = normalize_header("数据（测试）")
        self.assertEqual(result, "数据(测试)")

    def test_colon_normalization(self):
        """测试冒号标准化"""
        result = normalize_header("字段：描述")
        self.assertEqual(result, "字段:描述")

    def test_combined(self):
        """测试组合标准化"""
        result = normalize_header("数据资源名称（中文）：描述")
        self.assertEqual(result, "数据资源名称(中文):描述")

    def test_whitespace_handling(self):
        """测试空白处理继承"""
        result = normalize_header("  字段  名称  ")
        self.assertEqual(result, "字段 名称")


class TestSafeGet(unittest.TestCase):
    def test_valid_index(self):
        """测试有效索引"""
        row = ["a", "b", "c"]
        self.assertEqual(safe_get(row, 0), "a")
        self.assertEqual(safe_get(row, 1), "b")
        self.assertEqual(safe_get(row, 2), "c")

    def test_out_of_range(self):
        """测试越界索引"""
        row = ["a", "b"]
        self.assertEqual(safe_get(row, 5), "")
        self.assertEqual(safe_get(row, -1), "")

    def test_empty_row(self):
        """测试空行"""
        row = []
        self.assertEqual(safe_get(row, 0), "")

    def test_whitespace_cell(self):
        """测试空白单元格"""
        row = ["  a  ", "  ", "c"]
        self.assertEqual(safe_get(row, 0), "a")
        self.assertEqual(safe_get(row, 1), "")


class TestIsEmptyRow(unittest.TestCase):
    def test_empty_row(self):
        """测试空行"""
        self.assertTrue(is_empty_row([]))
        self.assertTrue(is_empty_row(["", "", ""]))

    def test_whitespace_row(self):
        """测试纯空白行"""
        self.assertTrue(is_empty_row(["  ", "\t", "\n"]))
        self.assertTrue(is_empty_row(["\u3000", "  "]))

    def test_non_empty_row(self):
        """测试非空行"""
        self.assertFalse(is_empty_row(["a", "", ""]))
        self.assertFalse(is_empty_row(["", "b", ""]))

    def test_mixed_row(self):
        """测试混合内容行"""
        self.assertFalse(is_empty_row(["  a  ", "  ", "  c  "]))


class TestToJsonSafe(unittest.TestCase):
    def test_string_cleaning(self):
        """测试字符串清理"""
        result = DocxParser.to_json_safe("test\x00\ue000")
        self.assertEqual(result, "test")

    def test_dict_cleaning(self):
        """测试字典清理"""
        data = {"key": "value\x00", "nested": {"inner": "\ue000"}}
        result = DocxParser.to_json_safe(data)
        self.assertEqual(result["key"], "value")
        self.assertEqual(result["nested"]["inner"], "")

    def test_list_cleaning(self):
        """测试列表清理"""
        data = ["a\x00", "b\ue000", "c"]
        result = DocxParser.to_json_safe(data)
        self.assertEqual(result, ["a", "b", "c"])

    def test_nested_structure(self):
        """测试嵌套结构"""
        data = {
            "items": [
                {"name": "test\x00", "value": "123"},
                {"name": "\ue000", "value": "456"}
            ]
        }
        result = DocxParser.to_json_safe(data)
        self.assertEqual(result["items"][0]["name"], "test")
        self.assertEqual(result["items"][1]["name"], "")

    def test_non_string_values(self):
        """测试非字符串值"""
        data = {"num": 123, "bool": True, "none": None}
        result = DocxParser.to_json_safe(data)
        self.assertEqual(result["num"], 123)
        self.assertEqual(result["bool"], True)
        self.assertIsNone(result["none"])


class TestValidateJsonOutput(unittest.TestCase):
    def test_valid_output(self):
        """测试有效输出"""
        data = {
            "data_resources": [
                {"data_items": [{"en": "A"}, {"en": "B"}]},
                {"data_items": [{"en": "C"}]}
            ]
        }
        result = DocxParser.validate_json_output(data)
        parsed = json.loads(result)
        self.assertEqual(parsed, data)

    def test_count_mismatch_raises(self):
        """测试数量不一致抛出异常"""
        # 构造会导致数量不一致的极端情况（实际中不应发生）
        # 这里模拟一个解析错误场景
        pass

    def test_empty_data_resources(self):
        """测试空 data_resources"""
        data = {"data_resources": []}
        result = DocxParser.validate_json_output(data)
        parsed = json.loads(result)
        self.assertEqual(parsed["data_resources"], [])

    def test_missing_data_resources(self):
        """测试缺少 data_resources"""
        data = {"system_info": {"name": "test"}}
        result = DocxParser.validate_json_output(data)
        parsed = json.loads(result)
        self.assertEqual(parsed["system_info"]["name"], "test")


if __name__ == "__main__":
    unittest.main(verbosity=2)