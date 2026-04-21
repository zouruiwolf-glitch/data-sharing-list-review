# Parser API 文档

## 概述

Parser（`core/parser.py`）是 Word 文档解析器，负责从 `.docx` 文件中提取段落和表格内容，并提供文本标准化功能。

---

## 核心类

### `DocxParser`

统一 Word 解析器，一次性解析并缓存内容。

```python
class DocxParser:
    def __init__(self, docx_path: str):
        """
        初始化解析器。

        Args:
            docx_path: Word 文档路径

        Raises:
            ValueError: 文档损坏或不是有效的 docx 文件
        """

    @property
    def paragraphs(self) -> List[str]:
        """所有段落文本（已标准化）"""

    @property
    def tables(self) -> List[List[List[str]]]:
        """所有表格（二维数组，已标准化）"""

    @property
    def body_nodes(self) -> List[ET.Element]:
        """XML 正文节点（用于高级解析）"""

    def title_detected(self, *keywords: str) -> bool:
        """
        检查前3个段落是否包含所有关键词。

        Args:
            keywords: 关键词列表

        Returns:
            是否匹配
        """
```

---

## 辅助函数

### `normalize_text`

统一文本标准化，清理特殊字符。

```python
def normalize_text(text: str) -> str:
    """
    清理内容：
    - 全角空格 → 半角空格
    - 制表符、换行符 → 空格
    - 控制字符（0x00-0x08, 0x0b-0x0c, 0x0e-0x1f）→ 空格
    - PUA 字符（\ue000-\uf8ff）→ 删除
    - 多空格合并为单空格
    - 首尾空白去除
    """
```

### `normalize_header`

表头专用标准化，额外统一括号和冒号。

```python
def normalize_header(text: str) -> str:
    """
    在 normalize_text 基础上：
    - 中文括号（（））→ 英文括号(())
    - 中文冒号（：）→ 英文冒号(:)
    """
```

### `safe_get`

安全获取单元格内容。

```python
def safe_get(row: List[str], idx: int) -> str:
    """
    Args:
        row: 表格行
        idx: 列索引

    Returns:
        标准化后的内容，越界返回空字符串
    """
```

### `is_empty_row`

判断一行是否全部为空。

```python
def is_empty_row(row: List[str]) -> bool:
    """
    Args:
        row: 表格行

    Returns:
        所有单元格是否为空（含空白字符）
    """
```

---

## 静态方法

### `to_json_safe`

递归清理对象中的非法 JSON 字符。

```python
@staticmethod
def to_json_safe(obj: Any) -> Any:
    """
    清理控制字符和 PUA 字符，确保 JSON 序列化安全。

    Args:
        obj:任意对象（str/dict/list/其他）

    Returns:
        清理后的对象
    """
```

### `validate_json_output`

安全的 JSON 输出，带二次验证。

```python
@staticmethod
def validate_json_output(data: Dict[str, Any]) -> str:
    """
    Args:
        data: 要输出的数据

    Returns:
        JSON 字符串

    Raises:
        ValueError: data_items 数量不一致（检测提取异常）
    """
```

---

## 使用示例

### 基本解析

```python
from core.parser import DocxParser

parser = DocxParser("附件1-5：数据共享清单（试运行环节）.docx")

# 获取段落
for para in parser.paragraphs:
    print(para)

# 获取表格
for table in parser.tables:
    for row in table:
        print(row)
```

### 标题检测

```python
parser = DocxParser(docx_path)
if parser.title_detected("数据共享清单", "试运行"):
    print("文档类型识别成功")
```

### 文本标准化

```python
from core.parser import normalize_text, normalize_header

# 清理特殊空白
text = normalize_text("数据\u3000资源\t名称")
# → "数据 资源 名称"

# 统一括号
header = normalize_header("数据资源名称（中文）")
# → "数据资源名称(中文)"
```

### JSON 安全输出

```python
from core.parser import DocxParser

# 清理非法字符
data = {"name": "测试\x00\ue000"}
cleaned = DocxParser.to_json_safe(data)
# → {"name": "测试"}

# 安全序列化
json_str = DocxParser.validate_json_output(extraction_result)
```

---

## 表格数据提取模式

```python
from core.parser import DocxParser, safe_get, is_empty_row

parser = DocxParser(docx_path)

for table in parser.tables:
    # 假设第一行是表头
    headers = [normalize_header(h) for h in table[0]]

    for row in table[1:]:
        if is_empty_row(row):
            continue  # 跳过空行

        # 按列名提取
        name = safe_get(row, 0)
        value = safe_get(row, 1)
```

---

## 异常处理

```python
from core.parser import DocxParser
import zipfile

try:
    parser = DocxParser("invalid.docx")
    paragraphs = parser.paragraphs  # 触发解析
except ValueError as e:
    print(f"文档损坏: {e}")
except zipfile.BadZipFile:
    print("不是有效的 docx 文件")
```

---

## 扩展提取器指南

### 自定义提取器模式

```python
from core.parser import DocxParser, normalize_text, safe_get, is_empty_row

class CustomExtractor:
    EXPECTED_HEADERS = ["序号", "字段名称", "字段描述"]

    def __init__(self, parser: DocxParser):
        self.parser = parser

    def extract(self):
        for table in self.parser.tables:
            headers = [normalize_header(h) for h in table[0]]
            if not self._match_headers(headers):
                continue

            for row in table[1:]:
                if is_empty_row(row):
                    continue
                yield {
                    "序号": safe_get(row, 0),
                    "字段名称": safe_get(row, 1),
                    "字段描述": safe_get(row, 2),
                }

    def _match_headers(self, headers):
        return any(h in headers for h in self.EXPECTED_HEADERS)
```

---

## 性能说明

- 解析结果缓存：`paragraphs` 和 `tables` 属性只解析一次
- 大文件处理：使用 `zipfile.ZipFile` 流式读取 `word/document.xml`
- 编码处理：Windows 环境自动设置 UTF-8 输出