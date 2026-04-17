"""
LLM 客户端测试
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.llm_client import MockLLMClient, OpenAICompatibleLLMClient, create_llm_client


class TestMockLLMClient(unittest.TestCase):
    def setUp(self):
        self.client = MockLLMClient()

    def test_confirm(self):
        result = self.client.confirm(
            {"name": "敏感字段识别", "message": "检测到敏感字段"},
            {"value": "ID_CARD", "context": {}},
        )
        self.assertEqual(result["status"], "fail")
        self.assertGreaterEqual(result["confidence"], 0.8)

    def test_judge_business_irrelevant(self):
        result = self.client.judge(
            {"name": "业务无关表识别", "type": "semantic_check", "prompt": "判断是否为业务无关表"},
            {"value": "sys_config"},
            {},
        )
        self.assertEqual(result["status"], "fail")

    def test_judge_normal(self):
        result = self.client.judge(
            {"name": "业务无关表识别", "type": "semantic_check", "prompt": "判断是否为业务无关表"},
            {"value": "人口信息"},
            {},
        )
        self.assertEqual(result["status"], "pass")

    def test_generate(self):
        text = self.client.generate("hello")
        self.assertIn("MOCK_GENERATE", text)


class TestOpenAICompatibleLLMClient(unittest.TestCase):
    def test_parse_json_response(self):
        cases = [
            ('{"status": "pass", "confidence": 0.9, "reasoning": "ok"}', "pass", 0.9),
            ('```json\n{"status": "fail", "confidence": 0.85, "reasoning": "bad"}\n```', "fail", 0.85),
            ('invalid json', "manual_review", 0.0),
        ]
        for text, expected_status, expected_conf in cases:
            result = OpenAICompatibleLLMClient._parse_json_response(text)
            self.assertEqual(result["status"], expected_status)
            self.assertEqual(result["confidence"], expected_conf)

    def test_missing_api_key(self):
        import os
        # 临时清除环境变量
        original_key = os.environ.pop("LLM_API_KEY", None)
        try:
            with self.assertRaises(ValueError):
                OpenAICompatibleLLMClient()
        finally:
            if original_key:
                os.environ["LLM_API_KEY"] = original_key


class TestCreateLLMClient(unittest.TestCase):
    def test_mock(self):
        client = create_llm_client("mock")
        self.assertIsInstance(client, MockLLMClient)

    def test_auto_fallback(self):
        import os
        original_key = os.environ.pop("LLM_API_KEY", None)
        try:
            client = create_llm_client("auto")
            self.assertIsInstance(client, MockLLMClient)
        finally:
            if original_key:
                os.environ["LLM_API_KEY"] = original_key


if __name__ == "__main__":
    unittest.main(verbosity=2)
