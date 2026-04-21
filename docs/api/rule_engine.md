# 规则引擎 API 文档

## 概述

规则引擎（`core/rule_engine.py`）是审核系统的核心组件，采用三层执行模型（L1/L2/L3），支持多种规则类型，并通过 JSON 配置文件管理规则。

---

## 类与数据结构

### `Issue`

审核发现的问题对象。

```python
@dataclass
class Issue:
    rule_id: str          # 规则编号，如 "5-1-1-1"
    rule_name: str        # 规则名称，如 "系统上线时间必填"
    field_name: str       # 字段中文名，如 "上线时间"
    field_path: str       # 字段路径，如 "system_info.system_launch_time"
    severity: str         # 优先级: "high" | "medium" | "low"
    message: str          # 问题描述
    suggestion: str       # 修改建议
    value: Any            # 当前值
    layer: str            # 执行层级: "L1" | "L2" | "L3"
    confidence: float     # L2/L3 层置信度 (0.0-1.0)
    context: dict         # 上下文信息
```

### `RuleEngine`

规则执行引擎。

```python
class RuleEngine:
    def __init__(self, rules_path: str | Path, llm_client: Optional[LLMClient] = None):
        """
        初始化规则引擎。

        Args:
            rules_path: 规则 JSON 文件路径
            llm_client: LLM 客户端（用于 L2/L3 层语义判断）
        """

    def execute(self, data: Dict[str, Any]) -> List[Issue]:
        """
        执行所有规则检查。

        Args:
            data: 提取器返回的结构化数据

        Returns:
            发现的问题列表
        """
```

---

## 三层执行模型

| 层级 | 执行方式 | 适用规则类型 | 准确率 |
|------|----------|--------------|--------|
| **L1** | Python 直接执行 | 必填、枚举、范围、正则、格式等 | 100% |
| **L2** | Python 初筛 + LLM 复核 | 敏感词识别、关键词匹配 | 高 |
| **L3** | LLM 语义判断 | 业务语义判断（如业务无关表） | 中 |

### 层级判断逻辑

```python
@staticmethod
def _infer_layer(rule: dict) -> str:
    t = rule.get("type", "")
    if t in ("required", "conditional_required", "item_required",
             "regex", "enum", "range", "format", "conditional_format", "not_equal"):
        return "L1"
    elif t in ("sensitive_keyword", "keyword_match"):
        return "L2"
    return "L3"
```

---

## 规则类型

### L1 确定性规则

| 类型 | 说明 | 必需字段 |
|------|------|----------|
| `required` | 必填检查 | `field_path` |
| `conditional_required` | 条件必填 | `field_path`, `conditions` |
| `item_required` | 数组项必填 | `field_path` (含 `[]`) |
| `enum` | 枚举值检查 | `field_path`, `values` |
| `range` | 数值范围检查 | `field_path`, `operator`, `value` |
| `regex` | 正则匹配 | `field_path`, `pattern` |
| `format` | 格式检查 | `field_path`, `format` |
| `conditional_format` | 条件格式 | `field_path`, `format`, `conditions` |
| `not_equal` | 不相等检查 | `field_path`, `compare_path` |

### L2 半确定性规则

| 类型 | 说明 | 必需字段 |
|------|------|----------|
| `sensitive_keyword` | 敏感词检测 | `field_path`, `keywords` |

### L3 纯语义规则

| 类型 | 说明 |
|------|------|
| `semantic_check` | 业务语义判断 |

---

## 规则 JSON 格式

```json
{
  "document_type": "5-data-share-pilot-run",
  "version": "1.0",
  "updated": "2026-04-17",
  "rules": [
    {
      "id": "5-1-1-1",
      "name": "系统上线时间必填",
      "layer": "L1",
      "type": "required",
      "field_path": "system_info.system_launch_time",
      "field_name": "系统上线时间",
      "severity": "high",
      "message": "系统上线时间不能为空",
      "suggestion": "请填写系统上线时间，例如：2023年12月",
      "enabled": true
    },
    {
      "id": "5-1-2-4",
      "name": "大数据量时数据增量必填",
      "layer": "L1",
      "type": "conditional_required",
      "field_path": "data_resources[].data_increment",
      "conditions": [
        {"field_path": "data_resources[].current_data_volume", "operator": "gt", "value": 10000}
      ],
      "severity": "high",
      "message": "数据量超10000且持续更新，数据增量必须填",
      "suggestion": "请填写增量说明，例如：日均新增约30条",
      "enabled": true
    }
  ]
}
```

---

## 字段路径语法

支持嵌套对象和数组遍历：

| 路径 | 说明 |
|------|------|
| `system_info.system_launch_time` | 嵌套对象字段 |
| `data_resources[].resource_name` | 遍历数组所有元素 |
| `data_resources[].data_items[].data_item_cn` | 遍历嵌套数组 |

---

## 条件操作符

| 操作符 | 说明 | 示例 |
|--------|------|------|
| `eq` | 等于 | `{"operator": "eq", "value": "共享"}` |
| `ne` | 不等于 | `{"operator": "ne", "value": "不予共享"}` |
| `gt` | 大于 | `{"operator": "gt", "value": 10000}` |
| `gte` | 大于等于 | `{"operator": "gte", "value": 0}` |
| `lt` | 小于 | `{"operator": "lt", "value": 100}` |
| `lte` | 小于等于 | `{"operator": "lte", "value": 200}` |

---

## 使用示例

```python
from core.rule_engine import RuleEngine
from core.llm_client import create_llm_client

# 创建规则引擎（无 LLM）
engine = RuleEngine("rules/5-data-share-pilot-run.json")

# 创建规则引擎（带 LLM）
llm = create_llm_client("openai")
engine = RuleEngine("rules/5-data-share-pilot-run.json", llm_client=llm)

# 执行审核
data = {
    "system_info": {"system_launch_time": "", "system_name": "测试系统"},
    "data_resources": [{"current_data_volume": "50000", "data_increment": ""}]
}
issues = engine.execute(data)

# 查看结果
for issue in issues:
    print(f"[{issue.severity}] {issue.rule_id}: {issue.message}")
```

---

## 扩展指南

### 新增规则类型

1. 在 `RuleEngine` 类中添加 `_l1_xxx` 或 `_l2_xxx` 方法
2. 在 `_infer_layer` 中添加类型到层级的映射
3. 在规则 JSON 中使用新类型

### 自定义 LLM 客户端

实现 `LLMClient` 协议：

```python
class LLMClient(Protocol):
    def confirm(self, rule: dict, preliminary: dict) -> dict:
        """L2 层语义复核"""
        ...

    def judge(self, rule: dict, data: dict, context: dict) -> dict:
        """L3 层语义判断"""
        ...
```

---

## 错误处理

| 异常 | 说明 |
|------|------|
| `FileNotFoundError` | 规则文件不存在 |
| `json.JSONDecodeError` | 规则 JSON 格式无效 |