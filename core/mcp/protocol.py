"""
MCP 协议层实现（JSON-RPC 2.0 over stdio）

零外部依赖，纯标准库实现
"""

from __future__ import annotations

import json
import sys
import traceback
from typing import Any, Dict, List, Optional

from .tools import TOOLS
from .handlers import review_document, review_batch, get_trend_report, detect_document_type


class MCPServer:
    """
    MCP Server 实现。

    通过 stdio 进行 JSON-RPC 2.0 通信，
    兼容 OpenClaw / CoPaw / Claude Desktop / Cursor
    """

    def __init__(self, name: str = "data-sharing-review", version: str = "3.1.0"):
        self.name = name
        self.version = version
        self._tool_handlers: Dict[str, Any] = {}

    def register_tool_handler(self, name: str, handler: Any) -> None:
        """注册工具处理器"""
        self._tool_handlers[name] = handler

    def register_default_handlers(self) -> None:
        """注册默认工具处理器"""
        self._tool_handlers = {
            "review_document": review_document,
            "review_batch": review_batch,
            "get_trend_report": get_trend_report,
            "detect_document_type": detect_document_type,
        }

    def _send(self, data: Dict[str, Any]) -> None:
        """发送 JSON 响应"""
        text = json.dumps(data, ensure_ascii=False)
        sys.stdout.write(text + "\n")
        sys.stdout.flush()

    def _error_response(self, request_id: Any, message: str, code: int = -32000) -> Dict[str, Any]:
        """构建错误响应"""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": code, "message": message}
        }

    def _text_response(self, request_id: Any, text: str) -> Dict[str, Any]:
        """构建文本响应"""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "content": [{"type": "text", "text": text}],
                "isError": False
            }
        }

    def _handle_request(self, request: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """处理单个请求"""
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
                    "serverInfo": {"name": self.name, "version": self.version}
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
                handler = self._tool_handlers.get(name)
                if handler is None:
                    return self._error_response(request_id, f"未知工具: {name}", -32601)
                text = handler(**arguments)
                return self._text_response(request_id, text)
            except Exception as exc:
                tb = traceback.format_exc()
                print(f"[ERROR] Tool '{name}' failed: {exc}\n{tb}", file=sys.stderr)
                return self._error_response(request_id, f"{exc}")

        # -- unknown method --
        return self._error_response(request_id, f"未知方法: {method}", -32601)

    def run(self) -> None:
        """运行 MCP Server"""
        print(
            f"[{self.name} v{self.version}] MCP Server 启动中...",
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

                response = self._handle_request(request)
                if response is not None:
                    self._send(response)
        except KeyboardInterrupt:
            print(f"\n[{self.name}] 收到中断信号，服务已关闭。", file=sys.stderr)
            sys.exit(0)