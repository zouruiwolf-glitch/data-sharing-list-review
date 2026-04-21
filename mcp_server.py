#!/usr/bin/env python3
"""
MCP Server for 数据共享清单智能审核系统 v3.1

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

import sys
from pathlib import Path

# 确保项目根目录在路径中
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.mcp import MCPServer


def main() -> None:
    """MCP Server 主入口"""
    server = MCPServer(name="data-sharing-review", version="3.1.0")
    server.register_default_handlers()
    server.run()


if __name__ == "__main__":
    main()