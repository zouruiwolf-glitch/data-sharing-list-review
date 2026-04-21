"""
MCP Server 模块（v3.1）

提供 JSON-RPC 2.0 over stdio 协议实现，
兼容: 小龙虾 OpenClaw / 阿里 CoPaw / Claude Desktop / Cursor
"""

from .protocol import MCPServer
from .tools import TOOLS
from .handlers import review_document, review_batch, get_trend_report, detect_document_type

__all__ = [
    "MCPServer",
    "TOOLS",
    "review_document",
    "review_batch",
    "get_trend_report",
    "detect_document_type",
]