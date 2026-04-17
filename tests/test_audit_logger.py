"""Tests for core/audit_logger.py"""

import json
import tempfile
import unittest
from pathlib import Path

from core.audit_logger import (
    generate_trend_report,
    load_audit_records,
    save_audit_record,
)
from core.rule_engine import Issue


class TestSaveAuditRecord(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()) / "audit_test.jsonl"

    def tearDown(self):
        if self.tmp.exists():
            self.tmp.unlink()

    def test_save_and_load(self):
        result = {
            "doc_type": "5-data-share-pilot-run",
            "file_name": "test.docx",
            "issues": [
                Issue(
                    rule_id="r1",
                    rule_name="r1",
                    field_name="name",
                    field_path="name",
                    message="为空",
                    severity="high",
                )
            ],
            "quality_report": {"score": 85, "grade": "良好"},
            "conclusion": "⚠️ 需人工复核",
        }
        path = save_audit_record(result, log_path=self.tmp, extra={"operator": "tester"})
        self.assertTrue(path.exists())

        records = load_audit_records(self.tmp)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["doc_type"], "5-data-share-pilot-run")
        self.assertEqual(records[0]["issue_count"], 1)
        self.assertEqual(records[0]["severity_counts"]["high"], 1)
        self.assertEqual(records[0]["operator"], "tester")

    def test_multiple_records(self):
        for i in range(3):
            save_audit_record(
                {
                    "doc_type": "t",
                    "file_name": f"f{i}.docx",
                    "issues": [],
                    "quality_report": {"score": 90, "grade": "优"},
                    "conclusion": "✅ 通过",
                },
                log_path=self.tmp,
            )
        records = load_audit_records(self.tmp)
        self.assertEqual(len(records), 3)

    def test_missing_log_file(self):
        records = load_audit_records(self.tmp)
        self.assertEqual(records, [])


class TestGenerateTrendReport(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()) / "trend_test.jsonl"

    def tearDown(self):
        if self.tmp.exists():
            self.tmp.unlink()

    def test_empty(self):
        text = generate_trend_report(self.tmp)
        self.assertIn("暂无审核记录", text)

    def test_with_data(self):
        for _ in range(2):
            save_audit_record(
                {
                    "doc_type": "a",
                    "file_name": "x.docx",
                    "issues": [],
                    "quality_report": {"score": 80, "grade": "良"},
                    "conclusion": "✅ 通过",
                },
                log_path=self.tmp,
            )
        text = generate_trend_report(self.tmp)
        self.assertIn("累计审核文档", text)
        self.assertIn("2 份", text)


if __name__ == "__main__":
    unittest.main()
