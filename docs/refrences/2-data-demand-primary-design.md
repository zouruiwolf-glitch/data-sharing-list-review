# 2-data-demand-primary-design 审核要点

适用文档：`附件1-2：数据需求清单（初设环节）`

适用输入：`scripts/2-data-demand-primary-design.py` 的提取结果  
（`share_demand`、`collect_demand`、`meta`、`explain_rules`）

## 1. 审核范围

本附件包含两张清单，需分别审核：

- 附件1-2-1：数据共享需求清单（初设环节）
- 附件1-2-2：数据采集需求清单（初设环节）

## 2. 审核规则

### 2.1 文档完整性规则

规则编号：`2-1-0`

- 必须识别到两张清单标题（`title_1_detected=true` 且 `title_2_detected=true`）；
- 两张清单主表均应可识别（`share_demand.table_found=true`、`collect_demand.table_found=true`）；
- 两张清单表头字段不得缺失（`missing_headers` 为空）。

判定：
- 任一条件不满足 -> `不通过`（高优先级问题）。

### 2.2 共享需求清单必填规则

规则编号：`2-1-1`

对 `share_demand.records` 每一行检查以下字段非空：

- `serial_no`
- `duty_business_item`
- `application_scenario`
- `sharing_platform_name`
- `expected_sharing_method`
- `required_data_resource_name`
- `required_data_items`
- `data_resource_source_department`
- `expected_data_update_frequency`

判定：
- 任一字段为空 -> 该行 `不通过`（高优先级问题）。

### 2.3 共享平台与共享方式合规规则

规则编号：`2-1-2`

共享需求中应满足：

- `sharing_platform_name` 应体现共享平台范围（省/市/区共享平台）；
- `expected_sharing_method` 应为可执行的数据共享通道（如数据库表、接口、离线拷贝）；
- 原则上不得新建独立共享交换通道（按说明文本约束）。

判定：
- 平台名称明显不属于共享平台体系 -> `不通过`；
- 共享方式模糊不可执行 -> `需人工复核`；
- 明确提出新建共享交换通道 -> `不通过`。

### 2.4 采集需求清单必填规则

规则编号：`2-1-3`

对 `collect_demand.records` 每一行检查以下字段非空：

- `serial_no`
- `duty_business_item`
- `data_collection_content`
- `collection_target`
- `collection_method`
- `collected_data_items`

判定：
- 任一字段为空 -> 该行 `不通过`（高优先级问题）。

### 2.5 采集合规与重复采集控制规则

规则编号：`2-1-4`

- `collection_target` 应为明确管理服务对象（自然人/法人/其他）；
- `collection_method` 应为可落地采集方式（表单、文件上传、影像采集等）；
- 若可通过共享平台获取的数据被列入重复采集，应提示整改。

判定：
- 采集对象或方式语义不明确 -> `需人工复核`；
- 明显重复采集（可共享却要求再次采集）-> `不通过`。

### 2.6 数据项颗粒度规则

规则编号：`2-1-5`

- `required_data_items` / `collected_data_items` 应具体到字段级，不应仅写笼统概念；
- 数据项建议使用分隔符（如 `|`）列出，便于后续对接。

判定：
- 数据项过于笼统、不可落地 -> `需人工复核`；
- 数据项为空 -> 按必填规则直接 `不通过`。

## 3. 问题输出格式

建议在 `issues` 中统一输出：

```json
{
  "rule_id": "2-1-3",
  "section": "collect_demand",
  "field_name": "collection_method",
  "row_index": 4,
  "problem": "采集方式为空",
  "suggestion": "请补充可执行采集方式，如电子表单/文件上传",
  "severity": "high"
}
```

字段建议：

- `rule_id`：命中规则编号
- `section`：问题所在清单（`share_demand` / `collect_demand`）
- `field_name`：问题字段名
- `row_index`：表格行号
- `problem`：问题描述
- `suggestion`：修改建议
- `severity`：`high` / `medium` / `low`

## 4. 结论汇总规则

- 无问题 -> `通过`
- 存在 `high` 问题 -> `不通过`
- 仅存在 `medium/low` 问题 -> `需人工复核`
