# 数据共享清单智能审核系统 — 项目结构与技术文档

[![Python](https://img.shields.io/badge/Python-3.9%2B-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/Tests-136%20passed-brightgreen)](tests/)
[![Version](https://img.shields.io/badge/Version-v3.1.1-orange)](CHANGELOG.md)

> 政务数据源头治理工具集。自动识别、提取并审核数据共享清单材料，基于规则引擎（L1/L2/L3 三层执行模型）输出结构化审核报告（Markdown + Word）。

---

## 目录

- [一、系统架构](#一系统架构)
- [二、项目结构](#二项目结构)
- [三、模块职责详解](#三模块职责详解)
  - [core/ — 平台层核心](#core--平台层核心)
  - [extractors/ — 提取器插件层](#extractors--提取器插件层)
  - [rules/ — 结构化规则库](#rules--结构化规则库)
  - [tests/ — 测试层](#tests--测试层)
  - [docs/ — 文档中心](#docs--文档中心)
  - [scripts/ — v2.5 兼容层](#scripts--v25-兼容层)
  - [tools/ — 辅助工具](#tools--辅助工具)
- [四、数据流](#四数据流)
- [五、扩展指南](#五扩展指南)
  - [新增文档类型提取器](#新增文档类型提取器)
  - [新增审核规则](#新增审核规则)
  - [接入 MCP 智能体平台](#接入-mcp-智能体平台)
- [六、开发规范](#六开发规范)
- [七、相关文档](#七相关文档)

---

## 一、系统架构

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          用户交互层                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌──────────┐ │
│  │ CLI (review)│    │ MCP Server  │    │ 批量审核    │    │ 趋势统计 │ │
│  │ 单文档/批量 │    │ 智能体接入  │    │ ZIP 解压    │    │ JSONL    │ │
│  └─────────────┘    └─────────────┘    └─────────────┘    └──────────┘ │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                          智能处理层                                      │
│                                                                         │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                  │
│  │ 文档解析    │ -> │ 信息提取    │ -> │ 规则引擎    │                  │
│  │ DocxParser  │    │ Extractor   │    │ RuleEngine  │                  │
│  └─────────────┘    └─────────────┘    └─────────────┘                  │
│                               │            │  L1 确定性 Python          │
│                               │            │  L2 Python + LLM 复核      │
│                               ▼            │  L3 LLM 语义判断           │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                  │
│  │ 质量检查    │    │ 批量分析    │    │ 报告生成    │                  │
│  │ Quality     │    │ Batch       │    │ Report      │                  │
│  │ Checker     │    │ Analyzer    │    │ Generator   │                  │
│  └─────────────┘    └─────────────┘    └─────────────┘                  │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                          数据存储层                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                  │
│  │ 规则库      │    │ 审核记录    │    │ 报告档案    │                  │
│  │ rules/*.json│    │ data/*.jsonl│    │ reports/    │                  │
│  └─────────────┘    └─────────────┘    └─────────────┘                  │
└─────────────────────────────────────────────────────────────────────────┘
```

**核心设计原则**：

| 原则 | 说明 |
|------|------|
| **确定性优先** | 能用代码判断的绝不交给 LLM（L1 层 100% 准确） |
| **配置化驱动** | 规则以 JSON 维护，修改后即时生效，无需发版 |
| **LLM 分层** | L1 确定性 → L2 半确定 → L3 纯语义，逐级降级 |
| **插件扩展** | 新增文档类型只需新增一个 extractor 文件 |
| **零外部依赖** | 核心框架仅使用 Python 标准库 |

---

## 二、项目结构

```
data-sharing-list-review/
│
├── review.py                   # ⭐ CLI 统一入口
│                                 #   单文档审核 / 批量审核 / 趋势统计
│
├── mcp_server.py               # 🔌 MCP Server（stdio JSON-RPC）
│                                 #   兼容 OpenClaw / CoPaw / Claude Desktop
│
├── Makefile                    # 🛠️ 常用命令：install / test / clean
├── requirements.txt            # 📦 Python 依赖（仅 python-docx）
├── .gitignore                  # 🚫 Git 忽略规则
├── CHANGELOG.md                # 📝 版本更新日志
├── README.md                   # 📖 项目主说明（快速上手）
├── PROJECT_STRUCTURE.md        # 🏗️ 本文档（架构与技术详解）
│
├── core/                       # 🏗️ 平台层核心模块（纯 Python，零外部依赖）
│   ├── __init__.py
│   ├── parser.py               #   Word 文档统一解析器（表格/合并单元格）
│   ├── extractor_base.py       #   提取器基类（定义统一接口）
│   ├── rule_engine.py          #   规则引擎（L1/L2/L3 三层执行模型）
│   ├── report_generator.py     #   报告生成器（government/friendly/technical）
│   ├── quality_checker.py      #   提取质量检查与评分（0-100）
│   ├── batch_analyzer.py       #   批量跨文档共性问题分析 + LLM 归纳
│   ├── audit_logger.py         #   审核记录持久化（JSONL 格式）
│   ├── docx_exporter.py        #   Markdown → Word 导出封装
│   ├── llm_client.py           #   LLM 客户端（Mock + OpenAI 兼容 API）
│   ├── exceptions.py           #   错误分类模块（用户错误 vs 程序错误）
│   └── mcp/                    #   MCP Server 模块（JSON-RPC 协议）
│       ├── __init__.py         #     模块入口
│       ├── protocol.py         #     JSON-RPC 2.0 协议处理
│       ├── handlers.py         #     工具执行逻辑
│       └── tools.py            #     工具定义 JSON Schema
│
├── extractors/                 # 🔌 提取器插件层（5 个文档类型）
│   ├── __init__.py
│   ├── project_approval.py     #   附件1-1：数据需求清单（立项环节）
│   ├── primary_design_demand.py    #   附件1-2：数据需求清单（初设环节）
│   ├── share_primary_design.py     #   附件1-3：数据共享清单（初设环节）
│   ├── primary_acceptance.py       #   附件1-4：数据共享清单（初验环节）
│   └── pilot_run.py            #   附件1-5：数据共享清单（试运行环节）
│
├── rules/                      # 📋 结构化规则配置（JSON，61 条规则）
│   ├── 1-data-demand-project-approval.json
│   ├── 2-data-demand-primary-design.json
│   ├── 3-data-share-primary-design.json
│   ├── 4-data-share-primary-acceptance.json
│   └── 5-data-share-pilot-run.json
│
├── tests/                      # 🧪 自动化测试（unittest，136 个用例）
│   ├── fixtures/               #   测试固件（7 份模拟 docx）
│   ├── test_rule_engine.py     #   规则引擎单元测试（L1/L2/L3）
│   ├── test_parser.py          #   Parser 单元测试
│   ├── test_quality_checker.py #   质量检查测试
│   ├── test_report_generator.py    #   报告生成器测试
│   ├── test_edge_cases.py      #   边界情况测试
│   ├── test_integration.py     #   端到端集成测试（5 个文档类型）
│   ├── test_llm_client.py      #   LLM 客户端测试
│   ├── test_llm_integration.py #   LLM + 规则引擎集成测试
│   ├── test_batch_analyzer.py  #   批量分析器测试
│   └── test_audit_logger.py    #   审核记录持久化测试
│
├── docs/                       # 📚 文档中心
│   ├── PRD.md                  #   产品需求文档
│   ├── SKILL.md                #   Skill 使用说明
│   ├── 产品规划.md              #   产品规划与路线图
│   ├── refrences/              #   审核要点参考（Markdown 格式，5 份）
│   ├── design/                 #   设计文档（Word 样式规范等）
│   ├── api/                    #   API 文档
│   │   ├── rule_engine.md      #     规则引擎 API
│   │   └── parser.md           #     Parser API
│   └── guides/                 #   开发指南
│       └── testing.md          #     测试编写指南
│
├── scripts/                    # 📁 v2.5 遗留脚本（兼容保留）
│   ├── 1-5-*.py                #   原始提取脚本
│   ├── data_quality_check.py   #   数据质量检查（旧版）
│   ├── md_to_docx.py           #   Markdown 转 Word（基础版）
│   ├── md_to_docx_enhanced.py  #   Markdown 转 Word（增强版）
│   └── annotate_doc_11items.py #   文档标注工具
│
└── tools/                      # 🔧 辅助工具
    └── md_rule_converter.py    #   Markdown 审核要点 → JSON 规则草稿
```

---

## 三、模块职责详解

### `core/` — 平台层核心

| 模块 | 职责 | 关键技术 |
|------|------|---------|
| `parser.py` | 解析 Word 文档（.docx），提取表格、合并单元格、段落结构 | `python-docx` |
| `extractor_base.py` | 定义提取器基类，统一 `extract()` / `to_dict()` 接口 | 抽象基类模式 |
| `rule_engine.py` | 三层规则执行：L1 确定性 Python / L2 Python+LLM 复核 / L3 LLM 语义判断 | 规则配置驱动 |
| `report_generator.py` | 生成三种风格报告：government（正式）/ friendly（口语化）/ technical（技术化） | 纯字符串模板 |
| `quality_checker.py` | 评估提取完整性，输出评分（0-100）和等级（优/良/中/差） | 结构化校验 |
| `batch_analyzer.py` | 跨文档高频问题统计 + LLM 语义归纳共性问题 | Counter + LLM |
| `audit_logger.py` | 以 JSONL 格式持久化审核记录，支持趋势统计报告生成 | 追加写 + 聚合 |
| `docx_exporter.py` | 将 Markdown 报告转换为政府公文格式 Word | 子进程调用 |
| `llm_client.py` | 抽象 LLM 调用，`MockLLMClient`（离线）/ `OpenAICompatibleLLMClient`（在线） | `urllib` 标准库 |
| `exceptions.py` | 错误分类：区分用户错误（输入问题）和程序错误（内部异常） | 异常类继承 |
| `mcp/` | MCP Server 模块，JSON-RPC 2.0 over stdio 协议实现 | 纯标准库 |

### `extractors/` — 提取器插件层

每个提取器对应一个政务文档环节，继承 `core/extractor_base.py` 的 `BaseExtractor`。

```python
class PilotRunExtractor(BaseExtractor):
    """附件1-5：数据共享清单（试运行环节）提取器"""
    
    def extract(self) -> ExtractionResult:
        # 1. 从 parser 读取表格
        # 2. 映射到结构化 schema
        # 3. 返回 ExtractionResult
        pass
```

**5 个提取器覆盖的环节**：

| 提取器 | 文档类型 | 关键提取字段 |
|--------|---------|------------|
| `ProjectApprovalExtractor` | 立项 | 来源方式、所需数据资源名称、来源部门 |
| `PrimaryDesignDemandExtractor` | 初设需求 | 职责业务事项、应用场景、共享方式、数据项 |
| `SharePrimaryDesignExtractor` | 初设共享 | 数据资源名称、摘要、更新频率、共享类型 |
| `PrimaryAcceptanceExtractor` | 初验 | 数据项类型、共享类型、开放类型、更新周期 |
| `PilotRunExtractor` | 试运行 | 上线时间、数据量、数据增量、数据项描述 |

### `rules/` — 结构化规则库

61 条 JSON 规则，按文档类型分 5 个文件。每条规则包含：

```json
{
  "id": "5-1-1-5",
  "name": "数据项中文描述不能为空",
  "type": "required",
  "field_path": "data_resources[].data_items[].data_item_cn",
  "severity": "high",
  "message": "数据项中文描述不能为空",
  "suggestion": "请补充对应的中文描述，例如：住户姓名"
}
```

**支持的规则类型**：`required` / `enum` / `range` / `regex` / `format` / `conditional_required` / `conditional_format` / `not_equal` / `item_required` / `semantic_check`

### `tests/` — 测试层

| 测试文件 | 覆盖范围 | 用例数 |
|---------|---------|--------|
| `test_rule_engine.py` | L1 各规则类型（必填/枚举/范围/正则/条件等） | ~25 |
| `test_parser.py` | Parser 文本标准化、表格提取、异常处理 | ~14 |
| `test_quality_checker.py` | 质量检查评分、等级判定、字段验证 | ~16 |
| `test_report_generator.py` | 三种风格报告生成、结论判定 | ~19 |
| `test_edge_cases.py` | 边界情况（空文档、损坏文档、大文档） | ~12 |
| `test_integration.py` | 5 个文档类型的端到端流程 | ~7 |
| `test_llm_client.py` | MockLLM / OpenAICompatibleLLM / 工厂函数 | ~5 |
| `test_llm_integration.py` | L2 敏感词复核 + L3 语义判断 | ~4 |
| `test_batch_analyzer.py` | 批量统计 + LLM 归纳 + 格式化 | ~7 |
| `test_audit_logger.py` | JSONL 持久化 + 趋势报告 | ~5 |

**测试固件**（`tests/fixtures/`）：7 份模拟 docx，覆盖短/中/长篇幅和边缘/复杂/合规场景。

### `docs/` — 文档中心

| 文档 | 说明 |
|------|------|
| `PRD.md` | 完整产品需求文档，含架构设计、功能规格、路线图 |
| `SKILL.md` | Agent 调用流程、报告格式标准、输入输出规范 |
| `产品规划.md` | 产品愿景、用户画像、竞品分析、迭代节奏 |
| `refrences/*.md` | 5 份审核要点原文（Markdown 格式，可直接编辑） |
| `design/*.md` | Word 样式规范说明、格式优化对比 |
| `api/rule_engine.md` | 规则引擎 API 文档（三层模型、规则 JSON 格式） |
| `api/parser.md` | Parser API 文档（文本标准化、表格提取） |
| `guides/testing.md` | 测试编写指南（命名规范、测试模板） |

### `scripts/` — v2.5 兼容层

保留原始 v2.5 脚本，用于：
- 历史版本对比验证
- 独立场景快速调试
- 新提取器开发时的参考实现

**注意**：v3.1 的所有生产功能已通过 `review.py` 统一入口调用，不建议直接使用 `scripts/` 下的脚本。

### `tools/` — 辅助工具

| 工具 | 用途 |
|------|------|
| `md_rule_converter.py` | 将 Markdown 格式的审核要点草稿翻译为 JSON 规则草稿，减少规则录入工作量 |

---

## 四、数据流

### 单文档审核流程

```
输入 docx
  │
  ▼
detect_document_type(file_name)  ──► 识别文档类型
  │
  ▼
DocxParser 解析 Word 表格/段落
  │
  ▼
对应 Extractor 提取结构化数据
  │
  ├── 系统信息（名称、单位、上线时间）
  ├── 数据资源列表（名称、摘要、数据量、增量）
  └── 数据项列表（中文名、英文名、类型、描述）
  │
  ▼
check_extraction_quality()  ──► 质量评分
  │
  ▼
RuleEngine 加载对应 rules/*.json
  │
  ├── L1 层：Python 直接执行（100% 准确）
  ├── L2 层：Python 初筛 + LLM 语义复核
  └── L3 层：LLM 语义判断 + 置信度标注
  │
  ▼
ReportGenerator 生成 Markdown 报告
  │
  ├── government 风格：正式公文、适合存档
  ├── friendly 风格：口语化、带整改步骤
  └── technical 风格：含字段路径、原始值、层级标注
  │
  ▼
docx_exporter ──► 转换为 Word 文档
  │
  ▼
audit_logger ──► 追加写入 data/audit_logs.jsonl
  │
  ▼
输出：md 报告 + docx 报告 + 审核记录
```

### 批量审核流程

```
输入 zip（含多个 docx）
  │
  ▼
解压 → 遍历所有 docx
  │
  ▼
对每个 docx 执行「单文档审核流程」
  │
  ▼
汇总所有 issues
  │
  ├── summarize_issues() ──► 高频字段/规则 Top 5 统计
  └── llm_summarize() ──► LLM 语义归纳共性问题
  │
  ▼
generate_batch_summary() ──► 批量总览报告
  │
  ▼
输出：各文档独立报告 + 批量总览报告（含跨文档分析）
```

---

## 五、扩展指南

### 新增文档类型提取器

1. 在 `extractors/` 新建 `xxx_extractor.py`
2. 继承 `core/extractor_base.BaseExtractor`
3. 实现 `extract()` 方法，返回 `ExtractionResult`
4. 在 `review.py` 的 `DOCUMENT_MAP` 中注册文件名关键词和提取器类
5. 在 `rules/` 新建对应的 `xxx.json` 规则文件
6. 在 `tests/` 添加集成测试

### 新增审核规则

**方式一（推荐）**：直接编辑 `rules/*.json`

```json
{
  "id": "5-1-1-x",
  "name": "新规则名称",
  "type": "required",
  "field_path": "data_resources[].xxx",
  "severity": "high",
  "message": "问题描述",
  "suggestion": "修改建议"
}
```

**方式二**：用工具将 Markdown 草稿转为 JSON 草稿

```bash
python tools/md_rule_converter.py \
  --md docs/refrences/xxx.md \
  --json rules/xxx-draft.json
```

### 接入 MCP 智能体平台

#### 方式一：一键脚本安装（推荐）

```bash
# 跨平台 Python 脚本，带交互式引导
python3 scripts/install_mcp.py
```

脚本自动完成：检测 Python → 安装依赖 → 检测平台 → 生成配置 → 验证启动。

#### 方式二：手动配置

**Claude Desktop**

编辑 `~/Library/Application Support/Claude/claude_desktop_config.json`（macOS）：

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

**小龙虾 OpenClaw**

在配置文件的 `mcp.servers` 段中添加：

```yaml
mcp:
  servers:
    data-sharing-review:
      command: python3
      args:
        - /absolute/path/to/mcp_server.py
```

重启网关：`clawdbot gateway restart`

**阿里 CoPaw**

编辑 `~/.copaw/config.yaml`，添加同上 YAML 片段，然后 `copaw start`。

#### 方式三：Skills Hub 安装（推荐）

项目提供 `skills/openclaw/` 和 `skills/copaw/` 两套 Skill 配置，可直接安装：

```bash
# OpenClaw / CoPaw 命令行安装
clawhub install data-sharing-review   # 或
copaw skills install data-sharing-review

# 手动复制
# cp -r skills/openclaw/ ~/.openclaw/skills/data-sharing-review/
# cp -r skills/copaw/ ~/.copaw/skills/data-sharing-review/
```

安装后，技能会自动注册 MCP 服务器，无需手动编辑配置文件。

**支持的 MCP 工具**：

| 工具名 | 功能 |
|--------|------|
| `review_document` | 单文档审核，返回 Markdown 报告 |
| `review_batch` | 批量审核 ZIP 包 |
| `get_trend_report` | 生成趋势统计报告 |
| `detect_document_type` | 识别文档类型 |

> 💡 零外部依赖：纯 Python 标准库实现，无需安装 `mcp` SDK。

---

## 六、开发规范

| 规范 | 要求 |
|------|------|
| **Python 版本** | 3.9+ |
| **代码风格** | PEP 8 |
| **导入方式** | 优先绝对导入（`from core.xxx import ...`） |
| **测试框架** | `unittest`（标准库，无需 pytest） |
| **文档语言** | 代码注释和 docstring 使用中文 |
| **Git 提交** | `type: description`，type ∈ {feat, fix, docs, refactor, chore} |
| **版本号** | SemVer：`MAJOR.MINOR.PATCH` |

---

## 七、相关文档

| 文档 | 路径 | 说明 |
|------|------|------|
| 快速上手 | [`README.md`](README.md) | 安装、配置、CLI 用法、MCP 接入 |
| 版本历史 | [`CHANGELOG.md`](CHANGELOG.md) | v1.3.0 → v3.0.0 → v3.1.0 完整变更记录 |
| 产品需求 | [`docs/PRD.md`](docs/PRD.md) | 功能规格、验收标准、路线图 |
| Skill 说明 | [`docs/SKILL.md`](docs/SKILL.md) | Agent 调用规范、报告格式标准 |
| 审核要点 | [`docs/refrences/*.md`](docs/refrences/) | 5 份环节审核要点原文 |
