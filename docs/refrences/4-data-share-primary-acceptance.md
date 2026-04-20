# 4-data-share-primary-acceptance 审核要点

适用文档：`附件1-4：数据共享清单（初验环节）`

适用输入：`scripts/4-data-share-primary-acceptance.py` 的提取结果  
（`records`、`meta`、`explain_rules`）

## 1. 审核目标

- 校验共享清单结构完整性与字段规范性；
- 校验共享/开放属性及条件是否符合法规合规要求；
- 校验数据项级明细是否可落地（字段、类型、更新周期可执行）。

## 2. 审核规则

### 2.1 主表结构规则

规则编号：`4-1-0`

- 主表必须可识别（`table_found=true`）；
- 表头字段应完整：`序号`、`数据资源分类`、`数据资源名称`、`数据资源摘要`、`数据资源技术类型`、`数据项属性`、`数据项类型`、`共享类型`、`共享条件`、`开放类型`、`开放条件`、`更新周期`；
- 应有正式记录（仅“例/提示行”不计入正式记录）。

判定：
- 任一条件不满足 -> `不通过`（高优先级问题）。

### 2.2 必填字段规则（数据项级）

规则编号：`4-1-1`

对每条 `records` 记录检查以下字段非空：

- `serial_no`
- `data_resource_category`
- `data_resource_name`
- `data_resource_summary`
- `data_resource_tech_type`
- `data_item_attribute`
- `data_item_type`
- `share_type`
- `open_type`
- `update_cycle`

判定：
- 任一字段为空 -> 该行 `不通过`（高优先级问题）。

### 2.3 枚举值合规规则

规则编号：`4-1-2`

- `data_resource_category` 应在：基础数据类 / 主题数据类 / 业务数据类；
- `data_resource_tech_type` 应为可执行技术类型（如库表、接口）；
- `data_item_type` 应在：字符型 / 数值型 / 逻辑型；
- `share_type` 应在：无条件共享 / 有条件共享 / 不予共享；
- `open_type` 应在：无条件开放 / 有条件开放 / 不予开放；
- `update_cycle` 应为：年 / 月 / 周 / 日 / 实时更新（或明确等效表述）。

判定：
- 枚举明显不合法 -> `不通过`；
- 枚举表达存在轻微歧义 -> `需人工复核`。

### 2.4 条件字段联动规则

规则编号：`4-1-3`

共享与开放条件应联动校验：

- 当 `share_type` 为“有条件共享”或“不予共享”时，`share_condition` 必填，且应体现法律法规政策依据；
- 当 `open_type` 为“有条件开放”或“不予开放”时，`open_condition` 必填，且应体现法律法规政策依据；
- 当 `share_type` 为“无条件共享”时，`share_condition` 不应填写限制性条件；
- 当 `open_type` 为“无条件开放”时，`open_condition` 不应填写限制性条件。

判定：
- 条件应填未填 -> `不通过`；
- 条件缺少依据或表达模糊 -> `需人工复核`；
- 无条件但填写限制条款 -> `需人工复核`。

### 2.5 数据项级一致性规则

规则编号：`4-1-4`

- 同一 `serial_no + data_resource_name` 下可有多条数据项记录；
- 续行记录继承的资源级字段（分类、名称、摘要、技术类型、共享/开放属性、更新周期）应前后一致；
- 若同一资源下出现冲突值，应标记异常。

判定：
- 同一资源关键属性冲突 -> `不通过`；
- 非关键字段轻微不一致 -> `需人工复核`。

## 3. 问题输出格式

建议在 `issues` 中输出：

```json
{
  "rule_id": "4-1-3",
  "field_name": "share_condition",
  "row_index": 6,
  "problem": "有条件共享但未提供共享条件及法律依据",
  "suggestion": "请补充共享条件，并明确对应法律法规政策依据",
  "severity": "high"
}
```

字段建议：

- `rule_id`：命中规则编号
- `field_name`：问题字段名
- `row_index`：问题行号
- `problem`：问题描述
- `suggestion`：整改建议
- `severity`：`high` / `medium` / `low`

## 4. 结论汇总规则

- 无问题 -> `通过`
- 存在 `high` 问题 -> `不通过`
- 仅存在 `medium/low` 问题 -> `需人工复核`
