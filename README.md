# 数据共享清单智能审核系统

📋 **政务数据源头治理工具集 — v3.1**

自动识别、提取并审核数据需求清单/数据共享清单材料，基于**规则引擎（L1/L2/L3 三层执行模型）**输出结构化审核报告（Markdown + Word）。

> **版本状态**：已从 v2.5 脚本集合升级为 v3.0 可独立运行平台，v3.1 新增 MCP Server、批量分析、趋势统计、模拟文档识别，支持一键审核和批量处理。

---

## 一、Skill 概述

本 Skill 用于自动化审核数据共享清单相关材料，支持 5 种不同环节的文档类型，能够：

- 自动识别文档类型（根据文件名匹配）
- 提取文档中的关键填报信息
- 按照对应审核要点逐条检查
- 输出结构化审核报告（Markdown + Word）

---

## 二、支持的文档类型

| 序号 | 文档名称 | 对应脚本 | 审核要点 | 环节 |
|------|----------|----------|----------|------|
| 1 | 附件1-1：数据需求清单（立项环节） | `scripts/1-data-demand-project-approval.py` | `docs/refrences/1-data-demand-project-approval.md` | 立项 |
| 2 | 附件1-2：数据需求清单（初设环节） | `scripts/2-data-demand-primary-design.py` | `docs/refrences/2-data-demand-primary-design.md` | 初设 |
| 3 | 附件1-3：数据共享清单（初设环节） | `scripts/3-data-share-primary-design.py` | `docs/refrences/3-data-share-primary-design.md` | 初设 |
| 4 | 附件1-4：数据共享清单（初验环节） | `scripts/4-data-share-primary-acceptance.py` | `docs/refrences/4-data-share-primary-acceptance.md` | 初验 |
| 5 | 附件1-5：数据共享清单（试运行环节） | `scripts/5-data-share-pilot-run.py` | `docs/refrences/5-data-share-pilot-run.md` | 试运行 |

---

## 三、目录结构

```
data-sharing-list-review/
├── docs/SKILL.md                           # Skill 主说明文件
├── README.md                          # 本说明文件
├── CHANGELOG.md                       # 更新日志
│
├── docs/refrences/                         # 审核要点文档
│   ├── 1-data-demand-project-approval.md
│   ├── 2-data-demand-primary-design.md
│   ├── 3-data-share-primary-design.md
│   ├── 4-data-share-primary-acceptance.md
│   ├── 5-data-share-pilot-run.md
│   └── 审核要点-*.docx                # Word 格式审核要点
│

├── extractors/                        # v3.0 提取器插件层
│   ├── project_approval.py            # 附件1-1
│   ├── primary_design_demand.py       # 附件1-2
│   ├── share_primary_design.py        # 附件1-3
│   ├── primary_acceptance.py          # 附件1-4
│   └── pilot_run.py                   # 附件1-5
│
├── rules/                             # 结构化规则配置（v3.0 核心）
│   ├── 1-data-demand-project-approval.json
│   ├── 2-data-demand-primary-design.json
│   ├── 3-data-share-primary-design.json
│   ├── 4-data-share-primary-acceptance.json
│   └── 5-data-share-pilot-run.json
│
├── core/                              # v3.0 平台层核心模块
│   ├── parser.py                      # 统一 Word 解析器
│   ├── extractor_base.py              # 提取器基类
│   ├── rule_engine.py                 # 规则引擎（L1/L2/L3）
│   ├── report_generator.py            # 报告生成器（三风格）
│   ├── quality_checker.py             # 提取质量检查
│   ├── batch_analyzer.py              # 批量跨文档分析
│   ├── audit_logger.py                # 审核记录持久化
│   ├── docx_exporter.py               # Word 导出封装
│   └── llm_client.py                  # LLM 客户端（L2/L3 语义层）
│
├── tests/                             # 自动化测试
│   ├── test_rule_engine.py
│   ├── test_integration.py
│   ├── test_llm_client.py
│   └── test_llm_integration.py
│
├── review.py                          # v3.0 统一执行入口
├── scripts/                           # v2.5 原始脚本（兼容保留）
│   └── ...
│
├── docs/refrences/                         # 自然语言审核要点文档
│   └── ...
│
└── docs/                              # 补充文档
    ├── Word样式规范说明.md
    └── Word样式优化对比.md
```

---

## 四、快速上手

### 4.1 安装依赖

```bash
# 方式一：pip 安装
pip install -r requirements.txt

# 方式二：Makefile
make install
```

> 核心框架仅依赖 Python 标准库，唯一外部依赖是 `python-docx`（用于 Word 导出）。

### 4.2 准备文档

v3.0 通过**文件名关键词**自动识别文档类型，请确保文件名包含对应环节：

| 文档类型 | 文件名需包含的关键词 | 示例 |
|---------|-------------------|------|
| 附件1-1 立项 | `立项` 或 `project-approval` | `附件1-1：数据需求清单（立项环节）.docx` |
| 附件1-2 初设需求 | `初设需求` 或 `primary-design-demand` | `附件1-2：数据需求清单（初设环节）.docx` |
| 附件1-3 初设共享 | `初设共享` 或 `primary-design-share` | `附件1-3：数据共享清单（初设环节）.docx` |
| 附件1-4 初验 | `初验` 或 `primary-acceptance` | `附件1-4：数据共享清单（初验环节）.docx` |
| 附件1-5 试运行 | `试运行` 或 `pilot-run` | `附件1-5：数据共享清单（试运行环节）.docx` |

> ⚠️ 目前项目**未附带示例 docx**，需使用真实的政务数据共享清单材料进行测试。

### 4.3 单文档审核

```bash
# 默认 government 风格（正式公文格式）
python review.py --input "附件1-5：数据共享清单（试运行环节）.docx"

# friendly 风格（面向业务人员，口语化、带整改步骤）
python review.py --input "xxx.docx" --style friendly --output-dir ./reports

# technical 风格（面向技术人员，含字段路径、原始值、L1/L2/L3 层级标注）
python review.py --input "xxx.docx" --style technical --output-dir ./reports
```

输出文件（默认在当前目录）：
- `xxx-审核报告.md` — Markdown 报告
- `xxx-审核报告.docx` — Word 报告（加 `--no-docx` 可跳过）

### 4.4 批量审核

将多个 docx 文件打包为 `.zip`，执行：

```bash
python review.py --input "月度材料.zip" --style friendly --output-dir ./reports
```

批量输出：
- 各文档独立报告（`xxx-审核报告.md/docx`）
- `批量审核总览报告.md` — 含汇总表 + **跨文档共性问题分析**（高频字段统计 + LLM 归纳）

### 4.5 接入 AI 智能体平台（MCP Server）

v3.0 已内置 **MCP Server**（`mcp_server.py`），可直接接入 **小龙虾 OpenClaw / 阿里 CoPaw / Claude Desktop / Cursor** 等支持 MCP 协议的 AI 智能体平台。

**提供的 MCP 工具：**

| 工具名 | 功能 |
|--------|------|
| `review_document` | 单文档审核，返回 Markdown 报告 |
| `review_batch` | 批量审核 ZIP 包，返回总览报告 + 各文档报告路径 |
| `get_trend_report` | 基于历史记录生成趋势统计报告 |
| `detect_document_type` | 根据文件名识别文档类型 |

**配置示例（Claude Desktop）：**

编辑 `~/Library/Application Support/Claude/claude_desktop_config.json`（macOS）或对应平台路径：

```json
{
  "mcpServers": {
    "data-sharing-review": {
      "command": "python3",
      "args": ["/absolute/path/to/mcp_server.py"]
    }
  }
}
```

**配置示例（阿里 CoPaw / 小龙虾 OpenClaw）：**

在对应平台的 MCP 配置或 Skills 配置中，添加：

```yaml
mcp:
  servers:
    data-sharing-review:
      command: python3
      args: [/absolute/path/to/mcp_server.py]
```

**使用方式（以 Claude 为例）：**

配置完成后，在对话中直接说：

```
请帮我审核 /Users/xxx/附件1-5：数据共享清单（试运行环节）.docx，用 friendly 风格
```

AI 会自动调用 `review_document` 工具，在聊天窗口返回审核报告。

> 💡 零外部依赖：MCP Server 使用纯 Python 标准库实现 JSON-RPC 2.0 over stdio，无需安装额外的 `mcp` SDK。

### 4.6 配置 LLM（可选）

v3.0 默认使用 `MockLLMClient`（离线运行，适合无网络/无 API Key 环境）。启用真实 LLM（Kimi / Moonshot / OpenAI 兼容）：

```bash
export LLM_API_KEY="your-api-key"
export LLM_BASE_URL="https://api.moonshot.cn/v1"   # 可选，默认 Moonshot
export LLM_MODEL="moonshot-v1-8k"                   # 可选

python review.py --input "xxx.docx" --llm openai
```

LLM 参与场景：
- **L2 层**：敏感词命中后由 LLM 复核，减少误报
- **L3 层**：语义判断（如"业务无关表识别"）
- **批量分析**：跨文档共性问题归纳

### 4.7 审核记录与趋势统计

每次审核默认自动写入 `data/audit_logs.jsonl`。查看历史趋势：

```bash
# 生成趋势统计报告
python review.py --input dummy.docx --trend --output-dir ./reports

# 跳过保存审核记录
python review.py --input "xxx.docx" --no-log
```

### 4.8 运行测试

```bash
make test
# 或
python3 -m unittest discover tests -v
```

当前共 **54 个测试用例**，覆盖规则引擎、集成流程、LLM 客户端、批量分析、持久化。

---

## 五、审核流程

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  上传文档    │ -> │ 识别文档类型 │ -> │ 提取填报信息 │ -> │ 执行审核规则 │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
                                                              │
                                                              v
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│  输出报告    | <- │ 转换为Word  │ <- │ 生成Markdown│ <- │ 汇总审核结论 │
└─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘
```

### 5.1 单文件审核流程（v3.0）

```
输入 docx
  │
  ▼
review.py 识别文档类型
  │
  ▼
DocxParser 统一解析 Word
  │
  ▼
对应 Extractor 提取结构化数据
  │
  ▼
RuleEngine 加载结构化 JSON 规则
  │
  ├── L1 层：Python 100% 执行（必填/枚举/范围/正则）
  ├── L2 层：Python 初筛 + LLM 语义复核
  └── L3 层：LLM 语义判断 + 置信度标注
  │
  ▼
ReportGenerator 生成 Markdown 报告
  │
  ▼
docx_exporter 转换为 Word 文档
```

### 5.2 三层执行模型

| 层级 | 执行方式 | 适用规则 | 准确率 |
|------|----------|----------|--------|
| **L1 确定性层** | Python 直接执行 | 必填、枚举、数值范围、正则、条件必填 | 100% |
| **L2 半确定性层** | Python 初筛 + LLM 复核 | 敏感词识别、关键词匹配 | 高（Python 兜底） |
| **L3 纯 LLM 层** | LLM 判断 + 置信度标注 | 语义判断（业务无关表、摘要质量等） | 中（带置信度） |

### 5.2 批量审核流程

1. **解压压缩包** - 识别所有符合条件的文档
2. **分类排序** - 按文档类型和环节顺序排列
3. **逐个审核** - 对每个文档执行单文件审核流程
4. **汇总报告** - 生成批量审核总览报告 + 各文档独立报告

---

## 六、审核要点速查

### 6.1 立项环节（附件1-1）

**核心规则：**
- 基础结构完整性（表头、记录识别）
- 必填字段：序号、来源方式、所需数据资源名称、数据资源来源部门
- 来源方式枚举值：共享、采集、采购
- 共享场景需明确来源单位

### 6.2 初设环节-需求清单（附件1-2）

**核心规则：**
- 必须包含两张清单（共享需求 + 采集需求）
- 共享需求：职责业务事项、应用场景、共享平台名称、期望共享方式、所需数据资源名称、所需数据项、数据资源来源部门、期望数据更新频率
- 采集需求：职责业务事项、数据采集内容、采集对象、采集方式、所采集数据项
- 共享方式不得新建独立交换通道
- 数据项需具体到字段级

### 6.3 初设环节-共享清单（附件1-3）

**核心规则：**
- 必填字段：序号、数据资源名称、数据资源摘要、数据更新频率
- 数据资源名称需具备业务可识别性
- 数据资源摘要需描述应用场景
- 更新频率需明确（实时/每日/每周/每月等）

### 6.4 初验环节（附件1-4）

**核心规则：**
- 数据项级必填字段完整
- 枚举值合规：数据资源分类、数据资源技术类型、数据项类型、共享类型、开放类型、更新周期
- 条件字段联动：有条件共享/开放需填写条件及法律依据
- 同一资源下多数据项属性一致性

### 6.5 试运行环节（附件1-5）

**核心规则：**
- **字段完整性**：系统上线时间、数据资源摘要、目前数据量、数据项中文描述（必填）
- **格式规范**：数据增量不得仅填纯数字；上线时间不得为 "/"
- **大数据量判定**：>10000条且持续更新需填写数据增量
- **数据项中文描述**：不得为空，不得与英文名一致
- **共享类型**："不予共享"需提供法律依据
- **业务相关性**：不得包含系统日志表、配置表等非业务表
- **数据量为0**：需备注说明业务价值

---

## 七、输出报告格式

### 7.1 报告内容结构

```markdown
# 数据共享清单审核报告

## 0. 数据提取质量说明
- 提取脚本版本、提取时间、质量评分、提取置信度

## 1. 文档信息
- 文档名称、审核类型、审核时间

## 2. 审核结论总览
- 总体结论（通过/不通过/需人工复核）
- 问题统计（高/中/低优先级数量）
- 审核摘要说明

## 3. 问题明细清单
- 按优先级分组的问题列表
  - 规则编号
  - 问题字段
  - 问题定位（行号/表名）
  - 问题描述
  - 修改建议
  - 优先级

## 4. 数据提取摘要
- 数据记录数量、关键字段摘要

## 5. 后续操作建议
- 整改指引、需人工复核事项说明
```

### 7.2 批量审核报告

批量审核时额外输出：
- 文档审核结果汇总表
- 跨文档共性问题
- 各文档主要问题摘要

---

## 八、审核结论判定标准

| 结论 | 判定条件 | 后续操作 |
|------|----------|----------|
| **通过** | 无问题或仅存在低优先级问题 | 无需修改，可直接使用 |
| **不通过** | 存在高优先级问题 | 需按问题清单逐项整改后重新提交 |
| **需人工复核** | 仅存在中/低优先级问题，或存在可疑提取项 | 需人工确认后决定是否通过 |

---

## 九、常见问题

### Q1: 文档无法识别怎么办？
**A:** 请检查文件名是否包含对应的关键词（如"数据共享清单（试运行环节）"），文件名需与支持的文档类型匹配。

### Q2: 审核报告中的问题定位准确吗？
**A:** 行号定位基于提取脚本解析结果，可能存在±1行误差，建议结合问题描述上下文定位。

### Q3: 数据提取质量评分低怎么办？
**A:** 质量评分<50时会建议重新提取；50-69分建议人工复核；≥70分基本可用。

### Q4: 可以审核非标准格式文档吗？
**A:** 本 Skill 针对标准模板设计，非标准格式文档可能无法正确提取信息，建议先标准化文档格式。

---

## 十、更新日志

参见 [CHANGELOG.md](./CHANGELOG.md)

---

## 十一、文件清单

### 11.1 核心文件
- `docs/SKILL.md` - Skill 主说明文件
- `README.md` - 本说明文件
- `CHANGELOG.md` - 更新日志

### 11.2 审核要点（Markdown + Word）
- `docs/refrences/1-data-demand-project-approval.md` + `.docx` - 立项环节审核要点
- `docs/refrences/2-data-demand-primary-design.md` + `.docx` - 初设环节需求清单审核要点
- `docs/refrences/3-data-share-primary-design.md` + `.docx` - 初设环节共享清单审核要点
- `docs/refrences/4-data-share-primary-acceptance.md` + `.docx` - 初验环节审核要点
- `docs/refrences/5-data-share-pilot-run.md` + `.docx` - 试运行环节审核要点

### 11.3 v3.0 核心模块
- `review.py` - 统一执行入口
- `core/parser.py` - 统一 Word 解析器
- `core/extractor_base.py` - 提取器基类
- `core/rule_engine.py` - 规则引擎（L1/L2/L3）
- `core/report_generator.py` - 报告生成器（三风格）
- `core/quality_checker.py` - 提取质量检查
- `core/batch_analyzer.py` - 批量跨文档分析
- `core/audit_logger.py` - 审核记录持久化
- `core/docx_exporter.py` - Word 导出封装
- `core/llm_client.py` - LLM 客户端

### 11.4 提取器插件（v3.0）
- `extractors/project_approval.py` - 立项环节
- `extractors/primary_design_demand.py` - 初设需求
- `extractors/share_primary_design.py` - 初设共享
- `extractors/primary_acceptance.py` - 初验环节
- `extractors/pilot_run.py` - 试运行环节

### 11.5 结构化规则（v3.0）
- `rules/1-data-demand-project-approval.json`
- `rules/2-data-demand-primary-design.json`
- `rules/3-data-share-primary-design.json`
- `rules/4-data-share-primary-acceptance.json`
- `rules/5-data-share-pilot-run.json`

### 11.6 保留的 v2.5 脚本
- `scripts/1-5-*.py` - 原始提取脚本
- `scripts/data_quality_check.py` - 数据质量检查
- `scripts/md_to_docx_enhanced.py` - Markdown 转 Word 工具

### 11.4 补充文档
- `docs/design/Word样式规范说明.md` - Word 文档格式规范
- `docs/design/Word样式优化对比.md` - 格式优化前后对比

---

**维护说明**：本 Skill 随业务规则变化持续更新，审核要点文档会定期同步最新政策要求。
