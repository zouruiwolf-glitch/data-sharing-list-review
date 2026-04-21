"""
MCP 工具定义（JSON Schema）

定义 4 个 MCP 工具：review_document、review_batch、get_trend_report、detect_document_type
"""

from __future__ import annotations

from typing import Any, Dict, List


TOOLS: List[Dict[str, Any]] = [
    {
        "name": "review_document",
        "description": (
            "审核单个数据共享清单 Word 文档（立项/初设需求/初设共享/初验/试运行环节），"
            "返回 Markdown 格式审核报告与审核结论。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "要审核的 Word 文档绝对路径或相对路径（.docx 格式）"
                },
                "style": {
                    "type": "string",
                    "enum": ["government", "friendly", "technical"],
                    "description": (
                        "报告风格: government=正式公文格式(适合存档转送); "
                        "friendly=面向业务人员(口语化、带整改步骤和示例); "
                        "technical=面向技术人员(含字段路径、原始值、L1/L2/L3层级标注)"
                    ),
                    "default": "government"
                },
                "llm_mode": {
                    "type": "string",
                    "enum": ["auto", "mock", "openai"],
                    "description": (
                        "LLM 客户端模式: auto 自动检测 LLM_API_KEY 环境变量，"
                        "未配置则回退到 mock(离线确定性结果); mock 始终离线; "
                        "openai 强制使用 OpenAI 兼容 API(需配置 LLM_API_KEY)"
                    ),
                    "default": "auto"
                }
            },
            "required": ["file_path"]
        }
    },
    {
        "name": "review_batch",
        "description": (
            "批量审核多个数据共享清单文档（压缩包内所有 .docx）。"
            "返回批量总览报告、跨文档共性问题分析与各文档报告文件路径。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "zip_path": {
                    "type": "string",
                    "description": "包含多个 docx 文件的 .zip 压缩包路径"
                },
                "style": {
                    "type": "string",
                    "enum": ["government", "friendly", "technical"],
                    "description": "报告风格",
                    "default": "government"
                },
                "llm_mode": {
                    "type": "string",
                    "enum": ["auto", "mock", "openai"],
                    "default": "auto"
                },
                "output_dir": {
                    "type": "string",
                    "description": "报告输出目录，默认使用系统临时目录",
                    "default": ""
                }
            },
            "required": ["zip_path"]
        }
    },
    {
        "name": "get_trend_report",
        "description": (
            "基于历史审核记录生成趋势统计报告。"
            "包含: 累计文档数、通过/不通过/人工复核分布、平均质量评分、文档类型分布。"
            "每次审核默认会自动保存记录到 data/audit_logs.jsonl。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {}
        }
    },
    {
        "name": "detect_document_type",
        "description": (
            "根据文件名自动识别数据共享清单的文档类型。"
            "可识别: 立项/初设需求/初设共享/初验/试运行 共5种环节。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Word 文档路径（仅需文件名用于识别）"
                }
            },
            "required": ["file_path"]
        }
    }
]