#!/usr/bin/env python3
"""
MCP Server for 数据共享清单智能审核系统 v3.0

标准 MCP (Model Context Protocol) Server，通过 stdio 通信，零外部依赖。
兼容: 小龙虾 OpenClaw / 阿里 CoPaw / Claude Desktop / Cursor

使用方法:
    1. 在 MCP Client 配置中添加:
       {
         "mcpServers": {
           "data-sharing-review": {
             "command": "python3",
             "args": ["/absolute/path/to/mcp_server.py"]
           }
         }
       }
    2. 或在 CoPaw / OpenClaw 的 Skills 配置中引用此文件

测试:
    echo '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}' | python3 mcp_server.py
"""

from __future__ import annotations

import json
import sys
import os
import tempfile
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional

# ------------------------------------------------------------------
# 路径设置
# ------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

# v3.0 核心模块
from review import detect_document_type, review_single, review_batch, generate_batch_summary, save_reports
from core.audit_logger import generate_trend_report
from core.llm_client import create_llm_client

SERVER_NAME = "data-sharing-review"
SERVER_VERSION = "3.1.0"

# ------------------------------------------------------------------
# 工具定义 (JSON Schema)
# ------------------------------------------------------------------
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

# ------------------------------------------------------------------
# 工具执行逻辑
# ------------------------------------------------------------------
def _review_document(file_path: str, style: str = "government", llm_mode: str = "auto") -> str:
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {path.resolve()}")

    llm_client = create_llm_client(llm_mode)
    result = review_single(path, style=style, llm_client=llm_client)

    lines = [
        f"✅ 审核完成: {result['conclusion']}",
        f"📄 文档类型: {result['doc_type']}",
        f"📊 提取质量: {result['quality_report'].get('grade', '未知')} "
        f"(评分 {result['quality_report'].get('score', 0)})",
        f"🔍 发现问题: {len(result['issues'])} 个",
        "",
        "---",
        result["md_content"],
    ]
    return "\n".join(lines)


def _review_batch(
    zip_path: str,
    style: str = "government",
    llm_mode: str = "auto",
    output_dir: str = ""
) -> str:
    path = Path(zip_path)
    if not path.exists():
        raise FileNotFoundError(f"压缩包不存在: {path.resolve()}")

    out = Path(output_dir) if output_dir else Path(tempfile.mkdtemp(prefix="review_batch_"))
    out.mkdir(parents=True, exist_ok=True)

    llm_client = create_llm_client(llm_mode)
    results = review_batch(path, style, out, llm_client=llm_client)

    summary_md = generate_batch_summary(results, path.name, style, llm_client=llm_client)
    summary_path = out / "批量审核总览报告.md"
    summary_path.write_text(summary_md, encoding="utf-8")

    for result in results:
        save_reports(result, out, with_docx=True)

    lines = [
        f"✅ 批量审核完成，共处理 {len(results)} 个文档",
        f"📁 报告输出目录: {out.resolve()}",
        "",
        "📄 生成的文件:",
    ]
    for f in sorted(out.iterdir()):
        emoji = "📋" if f.suffix == ".md" else "📝" if f.suffix == ".docx" else "📎"
        lines.append(f"  {emoji} {f.name}")
    lines.append("")
    lines.append("=== 批量审核总览报告 ===")
    lines.append(summary_md)

    return "\n".join(lines)


def _get_trend_report() -> str:
    return generate_trend_report()


def _detect_document_type(file_path: str) -> str:
    keyword, doc_type, extractor_cls = detect_document_type(Path(file_path).name)
    extractor_name = extractor_cls.__name__ if extractor_cls else "未找到"
    status = "✅ 可正常审核" if extractor_cls else "❌ 暂不支持该文档类型"
    return (
        f"文件名匹配: {keyword or '（模糊匹配）'}\n"
        f"文档类型 ID: {doc_type or '未知'}\n"
        f"提取器: {extractor_name}\n"
        f"状态: {status}"
    )


# ------------------------------------------------------------------
# MCP 协议层 (JSON-RPC 2.0 over stdio)
# ------------------------------------------------------------------
def _send(data: Dict[str, Any]) -> None:
    text = json.dumps(data, ensure_ascii=False)
    sys.stdout.write(text + "\n")
    sys.stdout.flush()


def _error_response(request_id: Any, message: str, code: int = -32000) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": code, "message": message}
    }


def _text_response(request_id: Any, text: str) -> Dict[str, Any]:
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "result": {
            "content": [{"type": "text", "text": text}],
            "isError": False
        }
    }


def _handle_request(request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    method = request.get("method", "")
    request_id = request.get("id")
    params = request.get("params", {}) or {}

    # Notifications (no id) — no response needed
    if request_id is None:
        return None

    # -- initialize handshake --
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION}
            }
        }

    # -- tools/list --
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {"tools": TOOLS}
        }

    # -- tools/call --
    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments", {}) or {}

        try:
            if name == "review_document":
                text = _review_document(**arguments)
            elif name == "review_batch":
                text = _review_batch(**arguments)
            elif name == "get_trend_report":
                text = _get_trend_report()
            elif name == "detect_document_type":
                text = _detect_document_type(**arguments)
            else:
                return _error_response(request_id, f"未知工具: {name}", -32601)
            return _text_response(request_id, text)
        except Exception as exc:
            tb = traceback.format_exc()
            print(f"[ERROR] Tool '{name}' failed: {exc}\n{tb}", file=sys.stderr)
            return _error_response(request_id, f"{exc}")

    # -- unknown method --
    return _error_response(request_id, f"未知方法: {method}", -32601)


def main() -> None:
    print(
        f"[{SERVER_NAME} v{SERVER_VERSION}] MCP Server 启动中...",
        file=sys.stderr
    )
    print("协议: JSON-RPC 2.0 over stdio | 零外部依赖", file=sys.stderr)
    print("等待 MCP Client 连接...", file=sys.stderr)

    try:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
            except json.JSONDecodeError:
                print(
                    f"[WARN] 收到非 JSON 输入，已忽略: {line[:100]}",
                    file=sys.stderr
                )
                continue

            response = _handle_request(request)
            if response is not None:
                _send(response)
    except KeyboardInterrupt:
        print(f"\n[{SERVER_NAME}] 收到中断信号，服务已关闭。", file=sys.stderr)
        sys.exit(0)


if __name__ == "__main__":
    main()
