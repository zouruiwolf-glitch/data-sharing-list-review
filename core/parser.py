"""
统一 Word 文档解析器（v3.0 平台层）

消除了 scripts/1-5-*.py 中重复出现的 docx 解析基础设施，
并继承了 5 号脚本中的最佳实践（JSON 安全清理、Windows 编码处理）。
"""

from __future__ import annotations

import io
import re
import sys
import zipfile
from typing import Any, Dict, List
from xml.etree import ElementTree as ET


# Windows 环境下提前设置 UTF-8 编码
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", newline="\n", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", newline="\n", errors="replace")

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def normalize_text(text: str) -> str:
    """统一文本标准化：清理特殊空白、控制字符和 PUA 字符。"""
    # 清理特殊空白字符
    text = text.replace("\u3000", " ").replace("\t", " ").replace("\n", " ").replace("\r", " ")
    # 清理所有控制字符（0x00-0x08, 0x0b-0x0c, 0x0e-0x1f）
    text = re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", " ", text)
    # 清理私有使用区字符（PUA）
    text = re.sub(r"[\ue000-\uf8ff]", "", text)
    text = text.strip()
    return re.sub(r"\s+", " ", text)


def normalize_header(text: str) -> str:
    """表头专用标准化：额外统一括号和冒号。"""
    return normalize_text(text).replace("（", "(").replace("）", ")").replace("：", ":")


def _extract_paragraph_text(node: ET.Element) -> str:
    """从 <w:p> 节点提取纯文本。"""
    text = "".join((t.text or "") for t in node.findall(".//w:t", NS))
    return normalize_text(text)


def _extract_table_rows(tbl: ET.Element) -> List[List[str]]:
    """从 <w:tbl> 节点提取二维表格。"""
    rows: List[List[str]] = []
    for tr in tbl.findall("w:tr", NS):
        cells: List[str] = []
        for tc in tr.findall("w:tc", NS):
            text = "".join((t.text or "") for t in tc.findall(".//w:t", NS))
            cells.append(normalize_text(text))
        rows.append(cells)
    return rows


def safe_get(row: List[str], idx: int) -> str:
    """安全获取单元格内容。"""
    if idx < 0 or idx >= len(row):
        return ""
    return normalize_text(row[idx])


def is_empty_row(row: List[str]) -> bool:
    """判断一行是否全部为空。"""
    return not any(normalize_text(c) for c in row)


class DocxParser:
    """
    统一 Word 解析器。

    一次性解析 docx 中的段落和表格并缓存，避免重复 IO 和 XML 解析。
    """

    def __init__(self, docx_path: str):
        self.path = docx_path
        self._paragraphs: List[str] | None = None
        self._tables: List[List[List[str]]] | None = None
        self._body_nodes: List[ET.Element] | None = None

    def _parse(self) -> None:
        """内部解析逻辑，仅执行一次。"""
        try:
            with zipfile.ZipFile(self.path, "r") as zf:
                xml_bytes = zf.read("word/document.xml")
        except zipfile.BadZipFile as exc:
            raise ValueError(f"文档损坏或不是有效的 docx 文件: {self.path}") from exc

        root = ET.fromstring(xml_bytes)
        body = root.find("w:body", NS)
        if body is None:
            raise ValueError(f"无法解析文档主体: {self.path}")

        self._body_nodes = list(body)
        self._paragraphs = []
        self._tables = []

        for node in self._body_nodes:
            if node.tag.endswith("}p"):
                text = _extract_paragraph_text(node)
                if text:
                    self._paragraphs.append(text)
            elif node.tag.endswith("}tbl"):
                rows = _extract_table_rows(node)
                if rows:
                    self._tables.append(rows)

    @property
    def paragraphs(self) -> List[str]:
        if self._paragraphs is None:
            self._parse()
        return self._paragraphs or []

    @property
    def tables(self) -> List[List[List[str]]]:
        if self._tables is None:
            self._parse()
        return self._tables or []

    @property
    def body_nodes(self) -> List[ET.Element]:
        if self._body_nodes is None:
            self._parse()
        return self._body_nodes or []

    def title_detected(self, *keywords: str) -> bool:
        """检查前3个段落是否同时包含所有关键词。"""
        title_text = " ".join(self.paragraphs[:3]) if self.paragraphs else ""
        return all(k in title_text for k in keywords)

    @staticmethod
    def to_json_safe(obj: Any) -> Any:
        """递归清理对象中的字符串，移除 JSON 非法字符（继承 5 号脚本最佳实践）。"""
        if isinstance(obj, str):
            return re.sub(r"[\x00-\x08\x0b\x0c\x0d\x0e-\x1f\ue000-\uf8ff]", "", obj)
        elif isinstance(obj, dict):
            return {k: DocxParser.to_json_safe(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [DocxParser.to_json_safe(item) for item in obj]
        return obj

    @staticmethod
    def validate_json_output(data: Dict[str, Any]) -> str:
        """安全的 JSON 输出，带二次验证（继承 5 号脚本最佳实践）。"""
        import json

        json_str = json.dumps(data, ensure_ascii=False, indent=2)
        parsed_back = json.loads(json_str)

        # 关键校验：data_resources 下的 data_items 数量
        data_resources = data.get("data_resources") or []
        original_counts = [len(r.get("data_items", [])) for r in data_resources]
        parsed_resources = parsed_back.get("data_resources") or []
        parsed_counts = [len(r.get("data_items", [])) for r in parsed_resources]

        if original_counts != parsed_counts:
            raise ValueError(f"JSON 输出校验失败: data_items 数量不一致 {original_counts} vs {parsed_counts}")

        return json_str
