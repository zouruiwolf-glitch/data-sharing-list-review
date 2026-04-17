"""Tests for core/batch_analyzer.py"""

import unittest

from core.batch_analyzer import format_batch_analysis, llm_summarize, summarize_issues
from core.llm_client import MockLLMClient
from core.rule_engine import Issue


class TestSummarizeIssues(unittest.TestCase):
    def test_empty(self):
        summary = summarize_issues([])
        self.assertEqual(summary["total_issues"], 0)
        self.assertEqual(summary["docs_with_issues"], 0)

    def test_basic(self):
        results = [
            {
                "file_name": "doc1.docx",
                "issues": [
                    Issue(rule_id="r1", rule_name="r1", field_name="name", field_path="name", message="为空", severity="high"),
                    Issue(rule_id="r2", rule_name="r2", field_name="age", field_path="age", message="格式错误", severity="medium"),
                ],
            },
            {
                "file_name": "doc2.docx",
                "issues": [
                    Issue(rule_id="r1", rule_name="r1", field_name="name", field_path="name", message="为空", severity="high"),
                ],
            },
            {
                "file_name": "doc3.docx",
                "issues": [],
            },
        ]
        summary = summarize_issues(results)
        self.assertEqual(summary["total_issues"], 3)
        self.assertEqual(summary["severity_counts"]["high"], 2)
        self.assertEqual(summary["severity_counts"]["medium"], 1)
        self.assertEqual(summary["top_fields"][0], ("name", 2))
        self.assertEqual(summary["top_messages"][0], ("为空", 2))
        self.assertEqual(summary["docs_without_issues"], 1)


class TestLLMSummarize(unittest.TestCase):
    def test_no_issues(self):
        client = MockLLMClient()
        text = llm_summarize([{"file_name": "a.docx", "issues": []}], client)
        self.assertIn("未发现明显问题", text)

    def test_with_mock(self):
        client = MockLLMClient()
        results = [
            {
                "file_name": "a.docx",
                "issues": [
                    Issue(rule_id="r1", rule_name="r1", field_name="name", field_path="name", message="为空", severity="high")
                ],
            }
        ]
        text = llm_summarize(results, client)
        # MockLLMClient.confirm 返回固定模式文本
        self.assertIn("MOCK", text)

    def test_none_client(self):
        text = llm_summarize([{"file_name": "a.docx", "issues": []}], None)
        self.assertIsNone(text)


class TestFormatBatchAnalysis(unittest.TestCase):
    def test_output(self):
        summary = {
            "total_issues": 5,
            "severity_counts": {"high": 3, "medium": 2},
            "top_fields": [("name", 3)],
            "top_messages": [("为空", 3)],
            "top_docs": [("a.docx", 3)],
            "docs_with_issues": 2,
            "docs_without_issues": 1,
        }
        md = format_batch_analysis(summary, llm_text="建议统一格式")
        self.assertIn("问题总数", md)
        self.assertIn("`name`", md)
        self.assertIn("建议统一格式", md)

    def test_no_llm_hint(self):
        summary = {
            "total_issues": 0,
            "severity_counts": {},
            "top_fields": [],
            "top_messages": [],
            "top_docs": [],
            "docs_with_issues": 0,
            "docs_without_issues": 1,
        }
        md = format_batch_analysis(summary, llm_text=None)
        self.assertIn("--llm openai", md)


if __name__ == "__main__":
    unittest.main()
