# 数据共享清单智能审核系统

[![Python](https://img.shields.io/badge/Python-3.9%2B-blue)](https://www.python.org/)
[![Tests](https://img.shields.io/badge/Tests-136%20passed-brightgreen)](tests/)
[![Version](https://img.shields.io/badge/Version-v3.1.1-orange)](CHANGELOG.md)

📋 **政务数据源头治理工具集**

自动识别、提取并审核数据共享清单材料，基于**规则引擎（L1/L2/L3 三层执行模型）**输出结构化审核报告（Markdown + Word）。

> **版本**：v3.1.1 | [CHANGELOG](CHANGELOG.md) | [项目结构与技术文档](PROJECT_STRUCTURE.md)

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

## 三、项目结构

```
data-sharing-list-review/
├── review.py              # ⭐ CLI 统一入口
├── mcp_server.py          # 🔌 MCP Server（AI 智能体接入）
├── core/                  # 🏗️ 平台层（解析器、规则引擎、报告生成器、LLM 客户端）
├── extractors/            # 🔌 提取器插件（5 个文档类型）
├── rules/                 # 📋 结构化规则配置（JSON，61 条规则）
├── tests/                 # 🧪 自动化测试（136 个用例）
│   └── fixtures/          #    测试固件（模拟文档）
├── docs/                  # 📚 文档中心（PRD、SKILL、审核要点、设计文档）
├── scripts/               # 📁 v2.5 兼容脚本
├── tools/                 # 🔧 辅助工具（规则转换器）
├── Makefile
├── requirements.txt
└── CHANGELOG.md
```

> 📖 **完整架构说明、模块职责、数据流、扩展指南** 请查看 [`PROJECT_STRUCTURE.md`](PROJECT_STRUCTURE.md)。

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

### 4.5 多场景部署方式

v3.1 支持 **五种部署形态**，从"一句话安装"到"开发调试"全覆盖：

| 部署方式 | 难度 | 适合人群 | 一句话说明 |
|---------|------|---------|-----------|
| **一键脚本安装** ⭐ | 🟢 零门槛 | 所有用户 | 运行脚本，自动检测平台、写入配置、验证启动 |
| **CLI 独立部署** | 🟢 低 | 审核员 | `make install` 后直接命令行使用 |
| **IDE 开发环境** | 🟡 中 | 开发者 | VSCode/PyCharm 打开项目，配置调试 |
| **Claude Desktop** | 🟡 中 | 技术人员 | 编辑 JSON 配置，重启后在聊天中使用 |
| **OpenClaw / CoPaw** | 🟡 中 | 智能体用户 | 配置 YAML，重启后在钉钉/飞书中 @机器人 |

---

#### ⭐ 场景零：一键脚本安装（推荐新手）

**Bash 方式（macOS / Linux）**

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/your-repo/data-sharing-list-review/main/scripts/install_mcp.sh)
```

**Python 方式（跨平台，带交互引导）**

```bash
python3 <(curl -fsSL https://raw.githubusercontent.com/your-repo/data-sharing-list-review/main/scripts/install_mcp.py)
```

**本地运行（已下载项目）**

```bash
cd data-sharing-list-review
python3 scripts/install_mcp.py
```

脚本会自动完成：
1. 检测 Python 3.9+ 环境
2. 安装 `python-docx` 依赖
3. 检测已安装的 AI 智能体平台（Claude Desktop / OpenClaw / CoPaw）
4. 自动生成并显示对应配置片段
5. 发送 `initialize` 请求验证 MCP Server 可正常启动

**对话式引导示例**：

```
$ python3 scripts/install_mcp.py
🦞 数据共享清单智能审核 — MCP 一键部署
✅ Python: python3
✅ Server: /Users/xxx/data-sharing-list-review/mcp_server.py
📦 安装依赖...
✅ 依赖安装完成

请选择要接入的 AI 智能体平台:
  1) Claude Desktop
  2) OpenClaw (小龙虾)
  3) CoPaw (阿里)
  4) 仅显示配置片段，手动粘贴
输入数字 [1-4]: 2

📝 OpenClaw (小龙虾) 配置片段:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
mcp:
  servers:
    data-sharing-review:
      command: python3
      args:
        - /Users/xxx/data-sharing-list-review/mcp_server.py
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
⚠️ 请手动将上述内容合并到: /Users/xxx/.xiachat/config.yaml

🧪 验证 MCP Server...
✅ MCP Server 响应正常 (data-sharing-review v3.1.0)

🎉 部署完成！重启 OpenClaw 后即可在聊天中使用。
```

---

#### 场景一：IDE 开发环境

#### 场景一：IDE 开发环境

**VSCode**

1. 打开项目文件夹
2. 选择 Python 解释器（Python 3.9+）
3. 安装依赖：`pip install -r requirements.txt`
4. 调试配置（`.vscode/launch.json`）：

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "review single",
      "type": "python",
      "request": "launch",
      "program": "${workspaceFolder}/review.py",
      "args": ["--input", "tests/fixtures/模拟文档-短篇幅-字段完整性问题.docx", "--style", "friendly"],
      "console": "integratedTerminal"
    },
    {
      "name": "run tests",
      "type": "python",
      "request": "launch",
      "module": "unittest",
      "args": ["discover", "tests", "-v"],
      "console": "integratedTerminal"
    }
  ]
}
```

**PyCharm**

1. `File → Open` 选择项目根目录
2. `Settings → Project → Python Interpreter` 选择 3.9+
3. 右键 `review.py` → `Run`（或配置 Run Configuration）

---

#### 场景二：CLI 独立部署（推荐生产环境）

适合数据管理科审核员在本地电脑直接执行审核任务。

```bash
# 1. 克隆或下载项目
cd data-sharing-list-review

# 2. 安装依赖
make install
# 或：pip install -r requirements.txt

# 3. 验证安装
make test

# 4. 开始审核
python review.py --input "附件1-5：数据共享清单（试运行环节）.docx" --style government
```

**系统要求**：Python 3.9+，macOS / Linux / Windows 均可。

---

#### 场景三：Claude Desktop（MCP）

适合已经在使用 Claude Desktop 的技术人员，通过聊天窗口直接发起审核。

**部署步骤**：

1. 确认 `mcp_server.py` 绝对路径（例如 `/Users/xxx/projects/data-sharing-list-review/mcp_server.py`）

2. 编辑 Claude Desktop 配置文件：
   - **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
   - **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`

3. 添加 MCP Server 配置：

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

4. 重启 Claude Desktop，左侧工具栏应出现 🔨 图标

5. 在对话中直接使用：

```
请帮我审核 /Users/xxx/附件1-5：数据共享清单（试运行环节）.docx，用 friendly 风格
```

---

#### 场景四：小龙虾 OpenClaw（MCP）

适合通过 **OpenClaw** 生态接入，支持 CLI、Skills Hub、WebSocket 等多种方式。

**部署步骤（CLI 方式）**：

1. 安装 OpenClaw CLI：

```bash
npm i -g @xiachat/cli
# 或：npm i -g clawdbot
```

2. 初始化并登录：

```bash
xiachat login
# 或：clawdbot onboard
```

3. 在 OpenClaw 配置文件的 `mcp.servers` 段中添加：

```yaml
mcp:
  servers:
    data-sharing-review:
      command: python3
      args:
        - /absolute/path/to/mcp_server.py
```

4. 重启 OpenClaw 网关：

```bash
xiachat restart
# 或：clawdbot gateway restart
```

5. 在 OpenClaw 聊天窗口中@机器人：

```
@claw 帮我审核一下这个文档 /Users/xxx/xxx.docx
```

> 📎 OpenClaw 支持 Skills Hub 一键导入：\`clawhub install data-sharing-review\`，或本地复制 \`skills/openclaw/\` 到 \`~/.openclaw/skills/\`。

---

#### 场景五：阿里 CoPaw（MCP）

适合钉钉/飞书用户，通过 **CoPaw** 在群聊中直接发起审核。

**部署步骤**：

1. 安装 CoPaw：

```bash
pip install copaw
# 或：curl -fsSL https://copaw.agentscope.io/install.sh | bash
```

2. 初始化配置：

```bash
copaw init --defaults
# 按提示配置模型 API Key（通义千问 / DeepSeek / Kimi 均可）
```

3. 编辑 CoPaw MCP 配置文件（通常在 `~/.copaw/config.yaml`）：

```yaml
mcp:
  servers:
    data-sharing-review:
      command: python3
      args:
        - /absolute/path/to/mcp_server.py
```

4. 启动 CoPaw：

```bash
copaw start
# 或：copaw app
```

5. 在钉钉/飞书群聊中 @CoPaw：

```
@CoPaw 审核 /path/to/附件1-5：数据共享清单（试运行环节）.docx
```

> 📎 CoPaw 支持运行时 MCP 热插拔，新增工具无需重启服务。

---

#### MCP 工具清单

以上四种 MCP 接入方式均支持以下 4 个工具：

| 工具名 | 功能 | 典型用法 |
|--------|------|---------|
| `review_document` | 单文档审核，返回 Markdown 报告 | "审核这份文档，用 friendly 风格" |
| `review_batch` | 批量审核 ZIP 包，返回总览报告 | "批量审核月度材料.zip" |
| `get_trend_report` | 基于历史记录生成趋势统计报告 | "查看审核趋势" |
| `detect_document_type` | 根据文件名识别文档类型 | "这是什么类型的文档" |

> 💡 **零外部依赖**：MCP Server 使用纯 Python 标准库实现 JSON-RPC 2.0 over stdio，无需安装额外的 `mcp` SDK。

### 4.6 配置 LLM（可选）

v3.1 默认使用 `MockLLMClient`（离线运行，适合无网络/无 API Key 环境）。启用真实 LLM（Kimi / Moonshot / OpenAI 兼容）：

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

### 5.1 单文件审核流程（v3.1）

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

### 11.3 v3.1 核心模块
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

### 11.4 提取器插件（v3.1）
- `extractors/project_approval.py` - 立项环节
- `extractors/primary_design_demand.py` - 初设需求
- `extractors/share_primary_design.py` - 初设共享
- `extractors/primary_acceptance.py` - 初验环节
- `extractors/pilot_run.py` - 试运行环节

### 11.5 结构化规则（v3.1）
- `rules/1-data-demand-project-approval.json`
- `rules/2-data-demand-primary-design.json`
- `rules/3-data-share-primary-design.json`
- `rules/4-data-share-primary-acceptance.json`
- `rules/5-data-share-pilot-run.json`

### 11.6 保留的 v2.5 兼容脚本
- `scripts/1-5-*.py` - 原始提取脚本
- `scripts/data_quality_check.py` - 数据质量检查
- `scripts/md_to_docx_enhanced.py` - Markdown 转 Word 工具

### 11.4 补充文档
- `docs/design/Word样式规范说明.md` - Word 文档格式规范
- `docs/design/Word样式优化对比.md` - 格式优化前后对比

---

**维护说明**：本 Skill 随业务规则变化持续更新，审核要点文档会定期同步最新政策要求。
