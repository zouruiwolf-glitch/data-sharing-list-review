# 项目结构说明

本文档说明 `data-sharing-list-review` v3.1 的目录组织规范，便于新成员快速定位文件。

```
data-sharing-list-review/
│
├── review.py                   # ⭐ CLI 统一入口（单文档 / 批量 / 趋势统计）
├── mcp_server.py               # MCP Server（接入 OpenClaw / CoPaw / Claude Desktop）
├── Makefile                    # 常用命令：install / test / clean
├── requirements.txt            # Python 依赖（仅 python-docx）
├── .gitignore                  # Git 忽略规则
├── CHANGELOG.md                # 版本更新日志
├── README.md                   # 项目主说明（快速上手）
├── PROJECT_STRUCTURE.md        # 本文档
│
├── core/                       # 🏗️ 平台层核心模块（纯 Python，零外部依赖）
│   ├── __init__.py
│   ├── parser.py               # Word 文档统一解析器
│   ├── extractor_base.py       # 提取器基类
│   ├── rule_engine.py          # 规则引擎（L1/L2/L3 三层执行模型）
│   ├── report_generator.py     # 报告生成器（government / friendly / technical）
│   ├── quality_checker.py      # 提取质量检查与评分
│   ├── batch_analyzer.py       # 批量跨文档共性问题分析
│   ├── audit_logger.py         # 审核记录持久化（JSONL）
│   ├── docx_exporter.py        # Markdown → Word 导出封装
│   └── llm_client.py           # LLM 客户端（Mock + OpenAI 兼容）
│
├── extractors/                 # 🔌 提取器插件层（5 个文档类型）
│   ├── __init__.py
│   ├── project_approval.py     # 附件1-1：立项环节
│   ├── primary_design_demand.py    # 附件1-2：初设需求
│   ├── share_primary_design.py     # 附件1-3：初设共享
│   ├── primary_acceptance.py       # 附件1-4：初验环节
│   └── pilot_run.py            # 附件1-5：试运行环节
│
├── rules/                      # 📋 结构化规则配置（JSON，61 条规则）
│   ├── 1-data-demand-project-approval.json
│   ├── 2-data-demand-primary-design.json
│   ├── 3-data-share-primary-design.json
│   ├── 4-data-share-primary-acceptance.json
│   └── 5-data-share-pilot-run.json
│
├── tests/                      # 🧪 自动化测试（unittest，54 个用例）
│   ├── fixtures/               # 测试固件（模拟文档 docx）
│   ├── test_rule_engine.py
│   ├── test_integration.py
│   ├── test_llm_client.py
│   ├── test_llm_integration.py
│   ├── test_batch_analyzer.py
│   └── test_audit_logger.py
│
├── docs/                       # 📚 文档中心
│   ├── PRD.md                  # 产品需求文档（原 PRD产品需求文档整合.md）
│   ├── SKILL.md                # Skill 使用说明
│   ├── 产品规划.md              # 产品规划文档
│   ├── refrences/              # 审核要点参考（Markdown 格式）
│   │   ├── 1-data-demand-project-approval.md
│   │   ├── 2-data-demand-primary-design.md
│   │   ├── 3-data-share-primary-design.md
│   │   ├── 4-data-share-primary-acceptance.md
│   │   └── 5-data-share-pilot-run.md
│   └── design/                 # 设计文档
│       ├── Word样式规范说明.md
│       └── Word样式优化对比.md
│
├── scripts/                    # 📁 v2.5 遗留脚本（兼容保留）
│   ├── 1-data-demand-project-approval.py
│   ├── 2-data-demand-primary-design.py
│   ├── 3-data-share-primary-design.py
│   ├── 4-data-share-primary-acceptance.py
│   ├── 5-data-share-pilot-run.py
│   ├── data_quality_check.py
│   ├── md_to_docx.py
│   ├── md_to_docx_enhanced.py
│   └── annotate_doc_11items.py
│
└── tools/                      # 🔧 辅助工具
    └── md_rule_converter.py    # Markdown 审核要点 → JSON 规则草稿
```

---

## 目录设计原则

| 原则 | 说明 |
|------|------|
| **入口清晰** | `review.py` 和 `mcp_server.py` 放在根目录，一眼可见 |
| **核心稳定** | `core/` 是平台层，接口稳定，新增功能不改动已有模块 |
| **插件扩展** | `extractors/` 按文档类型拆分，新增环节只需新增一个文件 |
| **规则独立** | `rules/*.json` 与代码解耦，修改规则无需发版 |
| **测试隔离** | `tests/` 与源码分离，`fixtures/` 收纳所有测试材料 |
| **文档集中** | `docs/` 统一管理产品文档、PRD、审核要点，避免散落在根目录 |
| **兼容保留** | `scripts/` 保留 v2.5 原始脚本，便于历史追溯和对比验证 |

---

## 快速定位

| 我想找... | 去这里 |
|-----------|--------|
| 跑单文档审核 | `python review.py --input xxx.docx` |
| 接入 AI 智能体 | 配置 `mcp_server.py` |
| 修改审核规则 | 编辑 `rules/*.json` |
| 新增文档类型提取器 | 在 `extractors/` 新增文件，继承 `core/extractor_base.py` |
| 看审核要点原文 | `docs/refrences/*.md` |
| 跑测试 | `make test` |
| 看版本历史 | `CHANGELOG.md` |
| 看使用说明 | `README.md` |
