# 测试编写指南

## 测试框架

本项目使用 Python 标准库 `unittest`，无需额外依赖（如 pytest）。

---

## 测试文件组织

```
tests/
├── test_rule_engine.py      # 规则引擎测试
├── test_parser.py           # Parser 测试
├── test_quality_checker.py  # 质量检查测试
├── test_report_generator.py # 报告生成测试
├── test_edge_cases.py       # 边界情况测试
├── test_integration.py      # 集成测试
├── test_llm_client.py       # LLM 客户端测试
├── test_batch_analyzer.py   # 批量分析测试
├── test_audit_logger.py     # 审核记录测试
└── fixtures/                # 测试固件（Word 文档）
    ├── 数据共享清单-试运行环节.docx
    └── 模拟文档-*.docx
```

---

## 测试命名规范

### 文件命名

- 前缀 `test_` + 模块名，如 `test_rule_engine.py`

### 类命名

- `Test` + 功能名，如 `TestL1Required`

### 方法命名

- `test_` + 具体场景，如 `test_pass`、`test_fail_empty`

---

## 测试结构模板

```python
"""
模块名 单元测试（unittest，无需 pytest 依赖）
"""

import sys
import unittest
from pathlib import Path

# 确保项目根目录在路径中
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.xxx import SomeClass


class TestSomeClass(unittest.TestCase):
    def test_normal_case(self):
        """测试正常情况"""
        obj = SomeClass()
        result = obj.method("input")
        self.assertEqual(result, "expected")

    def test_edge_case(self):
        """测试边界情况"""
        obj = SomeClass()
        result = obj.method("")  # 空输入
        self.assertEqual(result, "")

    def test_exception(self):
        """测试异常情况"""
        with self.assertRaises(ValueError):
            SomeClass().method(None)


if __name__ == "__main__":
    unittest.main(verbosity=2)
```

---

## 规则引擎测试模板

### 辅助函数

```python
import json
import tempfile
from pathlib import Path
from core.rule_engine import RuleEngine


def _make_engine(rules_data: dict) -> RuleEngine:
    """创建临时规则引擎"""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", encoding="utf-8", delete=False) as f:
        json.dump(rules_data, f, ensure_ascii=False)
        path = f.name
    engine = RuleEngine(path)
    Path(path).unlink(missing_ok=True)  # 清理临时文件
    return engine
```

### 测试用例

```python
class TestL1Required(unittest.TestCase):
    def test_pass(self):
        """测试正常通过"""
        engine = _make_engine({
            "rules": [
                {"id": "R1", "name": "必填", "type": "required",
                 "field_path": "name", "severity": "high", "message": "不能为空"}
            ]
        })
        self.assertEqual(len(engine.execute({"name": "test"})), 0)

    def test_fail_empty(self):
        """测试空值失败"""
        engine = _make_engine({
            "rules": [
                {"id": "R1", "name": "必填", "type": "required",
                 "field_path": "name", "severity": "high", "message": "不能为空"}
            ]
        })
        issues = engine.execute({"name": ""})
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].rule_id, "R1")
```

---

## Mock 使用

### MockLLMClient

使用内置的 MockLLMClient：

```python
from core.llm_client import MockLLMClient

class TestL2WithLLM(unittest.TestCase):
    def test_sensitive_keyword_with_llm(self):
        """测试 L2 层 LLM 复核"""
        mock_llm = MockLLMClient()
        engine = _make_engine({
            "rules": [
                {"id": "R1", "type": "sensitive_keyword", "layer": "L2",
                 "field_path": "field", "keywords": ["ID_CARD"],
                 "severity": "medium", "message": "敏感"}
            ]
        }, llm_client=mock_llm)

        issues = engine.execute({"field": "user_id_card"})
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0].layer, "L2")
```

---

## 集成测试

### 端到端测试

```python
class TestEndToEnd(unittest.TestCase):
    def test_5_pilot_run(self):
        """测试试运行环节完整流程"""
        docx_path = Path("tests/fixtures/数据共享清单-试运行环节.docx")
        result = review_single(docx_path, style="friendly")

        self.assertIn("file_name", result)
        self.assertIn("issues", result)
        self.assertIn("md_content", result)
        self.assertGreater(len(result["issues"]), 0)  # 应发现问题
```

---

## 边界情况测试

```python
class TestEdgeCases(unittest.TestCase):
    def test_empty_document(self):
        """测试空文档"""
        # 创建空文档或使用特定 fixture
        ...

    def test_corrupted_document(self):
        """测试损坏文档"""
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
            f.write(b"not a docx")
            f.flush()
            try:
                with self.assertRaises(ValueError):
                    DocxParser(f.name).paragraphs
            finally:
                Path(f.name).unlink()

    def test_large_document(self):
        """测试大文档性能"""
        # 构造大量数据
        data = {"data_items": [{"en": f"F{i}", "cn": f"字段{i}"} for i in range(200)]}
        engine = RuleEngine("rules/5-data-share-pilot-run.json")
        import time
        start = time.time()
        engine.execute(data)
        elapsed = time.time() - start
        self.assertLess(elapsed, 1.0)  # 应在1秒内完成
```

---

## 运行测试

### 全量测试

```bash
make test
# 或
python3 -m unittest discover tests -v
```

### 单个测试文件

```bash
python3 -m unittest tests.test_rule_engine -v
```

### 单个测试方法

```bash
python3 -m unittest tests.test_rule_engine.TestL1Range.test_gt -v
```

---

## 测试覆盖率目标

| 模块 | 目标覆盖率 |
|------|-----------|
| `core/rule_engine.py` | 90% |
| `core/parser.py` | 80% |
| `core/report_generator.py` | 85% |
| `core/quality_checker.py` | 80% |
| `core/llm_client.py` | 70% |

---

## 最佳实践

1. **每个功能点至少一个测试**
2. **边界值必须测试**（空值、最大值、最小值）
3. **异常情况必须测试**
4. **使用描述性的 test 方法名**
5. **添加 docstring 说明测试目的**
6. **清理临时文件和资源**
7. **避免测试间依赖**（每个测试独立）