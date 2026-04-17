"""
提取器基类（v3.0 平台层）

定义统一的提取结果 schema 和抽象接口，所有文档类型提取器均需继承此类。
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from typing import Any, Dict, List, TypedDict

from core.parser import DocxParser


class ExtractionMeta(TypedDict, total=False):
    title_detected: bool
    system_info_found: bool
    data_resource_found: bool
    data_resources_count: int
    total_data_items: int
    table_count: int
    notes_detected: bool
    missing_headers: List[str]


class ExtractionResult(TypedDict):
    """
    统一提取结果结构。

    所有提取器无论文档类型如何，都必须输出此结构，
    以便规则引擎和报告生成器能够统一处理。
    """

    document_type: str
    system_info: Dict[str, Any] | None
    data_resources: List[Dict[str, Any]]
    explain_rules: Dict[str, Any]
    meta: ExtractionMeta


class BaseExtractor(ABC):
    """
    文档提取器抽象基类。

    子类只需实现 `extract()` 方法，基类负责输出校验和 JSON 安全处理。
    """

    DOCUMENT_TYPE: str = ""

    def __init__(self, parser: DocxParser):
        self.parser = parser

    @abstractmethod
    def extract(self) -> ExtractionResult:
        """
        执行文档提取，返回统一结构的 ExtractionResult。

        子类实现时应注意：
        - 所有字符串字段建议通过 normalize_text() 清洗
        - 复杂表格逻辑优先使用 self.parser.tables
        - 最终输出通过 to_dict() 做 JSON 安全校验
        """
        ...

    def to_dict(self, result: ExtractionResult) -> Dict[str, Any]:
        """对提取结果做 JSON 安全清理并返回纯字典。"""
        return DocxParser.to_json_safe(dict(result))

    def to_json(self, result: ExtractionResult) -> str:
        """对提取结果做安全 JSON 序列化（带二次校验）。"""
        cleaned = self.to_dict(result)
        return DocxParser.validate_json_output(cleaned)

    @classmethod
    def from_path(cls, docx_path: str) -> "BaseExtractor":
        """工厂方法：从文件路径快速创建提取器实例。"""
        return cls(DocxParser(docx_path))
