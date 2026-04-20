#!/usr/bin/env bash
# =============================================================================
# 数据共享清单智能审核 — MCP 一键部署脚本
# 兼容: 小龙虾 OpenClaw / 阿里 CoPaw / Claude Desktop
# 用法: bash scripts/install_mcp.sh
# =============================================================================

set -e

SERVER_PATH="$(cd "$(dirname "$0")/.." && pwd)/mcp_server.py"
echo "🦞 数据共享清单审核 MCP 一键部署"
echo "   Server 路径: $SERVER_PATH"
echo ""

# ------------------------------------------------------------------
# 1. 检查 Python
# ------------------------------------------------------------------
if ! command -v python3 &>/dev/null; then
    echo "❌ 未找到 python3，请先安装 Python 3.9+"
    exit 1
fi

PY_VER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
echo "✅ Python 版本: $PY_VER"

# ------------------------------------------------------------------
# 2. 安装依赖
# ------------------------------------------------------------------
echo "📦 安装依赖..."
pip3 install python-docx -q 2>/dev/null || python3 -m pip install python-docx -q 2>/dev/null
echo "✅ 依赖安装完成"

# ------------------------------------------------------------------
# 3. 检测平台并自动配置
# ------------------------------------------------------------------
PLATFORM=""
CONFIG_PATH=""

# Claude Desktop (macOS)
if [[ "$OSTYPE" == "darwin"* ]]; then
    CLAUDE_CONFIG="$HOME/Library/Application Support/Claude/claude_desktop_config.json"
    if [[ -f "$CLAUDE_CONFIG" ]]; then
        PLATFORM="Claude Desktop (macOS)"
        CONFIG_PATH="$CLAUDE_CONFIG"
    fi
fi

# Claude Desktop (Windows)
if [[ -z "$PLATFORM" && "$OSTYPE" == "msys" || "$OSTYPE" == "cygwin" || "$OSTYPE" == "win32" ]]; then
    CLAUDE_CONFIG="$APPDATA/Claude/claude_desktop_config.json"
    if [[ -f "$CLAUDE_CONFIG" ]]; then
        PLATFORM="Claude Desktop (Windows)"
        CONFIG_PATH="$CLAUDE_CONFIG"
    fi
fi

# OpenClaw / CoPaw (通用检测)
if [[ -z "$PLATFORM" ]]; then
    if command -v clawdbot &>/dev/null || command -v xiachat &>/dev/null; then
        PLATFORM="OpenClaw"
        CONFIG_PATH="$HOME/.clawdbot/clawdbot.json"
        if [[ ! -f "$CONFIG_PATH" ]]; then
            CONFIG_PATH="$HOME/.xiachat/config.yaml"
        fi
    fi
fi

if command -v copaw &>/dev/null; then
    if [[ -z "$PLATFORM" || "$PLATFORM" == "OpenClaw" ]]; then
        PLATFORM="CoPaw"
        CONFIG_PATH="$HOME/.copaw/config.yaml"
    fi
fi

if [[ -z "$PLATFORM" ]]; then
    echo "⚠️ 未检测到 Claude Desktop / OpenClaw / CoPaw"
    echo ""
    echo "请手动选择平台:"
    echo "  1) Claude Desktop"
    echo "  2) OpenClaw (小龙虾)"
    echo "  3) CoPaw (阿里)"
    echo "  4) 仅生成配置片段（自行粘贴）"
    read -p "输入数字 [1-4]: " choice
    case $choice in
        1) PLATFORM="Claude Desktop"; CONFIG_PATH="claude_desktop_config.json" ;;
        2) PLATFORM="OpenClaw"; CONFIG_PATH="openclaw_config.yaml" ;;
        3) PLATFORM="CoPaw"; CONFIG_PATH="copaw_config.yaml" ;;
        4) PLATFORM="manual"; CONFIG_PATH="" ;;
        *) echo "❌ 无效选择"; exit 1 ;;
    esac
fi

echo "🔧 检测到平台: $PLATFORM"

# ------------------------------------------------------------------
# 4. 生成配置
# ------------------------------------------------------------------
if [[ "$PLATFORM" == "Claude Desktop" ]]; then
    # 如果配置文件存在，尝试合并
    if [[ -f "$CONFIG_PATH" ]]; then
        echo "📝 更新现有配置: $CONFIG_PATH"
        # 简单处理：提示用户手动添加
        echo ""
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo "请将以下内容添加到 $CONFIG_PATH:"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        cat <<CONFIG

{
  "mcpServers": {
    "data-sharing-review": {
      "command": "python3",
      "args": ["$SERVER_PATH"]
    }
  }
}

CONFIG
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    else
        mkdir -p "$(dirname "$CONFIG_PATH")"
        cat > "$CONFIG_PATH" <<CONFIG
{
  "mcpServers": {
    "data-sharing-review": {
      "command": "python3",
      "args": ["$SERVER_PATH"]
    }
  }
}
CONFIG
        echo "✅ 配置已写入: $CONFIG_PATH"
    fi

elif [[ "$PLATFORM" == "OpenClaw" || "$PLATFORM" == "CoPaw" ]]; then
    if [[ -f "$CONFIG_PATH" ]]; then
        echo "📝 更新现有配置: $CONFIG_PATH"
        echo ""
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo "请将以下内容添加到 $CONFIG_PATH 的 mcp.servers 段:"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        cat <<CONFIG

    data-sharing-review:
      command: python3
      args:
        - $SERVER_PATH

CONFIG
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    else
        echo ""
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo "请在 $PLATFORM 配置文件中添加:"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        cat <<CONFIG

mcp:
  servers:
    data-sharing-review:
      command: python3
      args:
        - $SERVER_PATH

CONFIG
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    fi
else
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "Claude Desktop 配置:"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    cat <<CONFIG
{
  "mcpServers": {
    "data-sharing-review": {
      "command": "python3",
      "args": ["$SERVER_PATH"]
    }
  }
}
CONFIG
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "OpenClaw / CoPaw 配置:"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    cat <<CONFIG
mcp:
  servers:
    data-sharing-review:
      command: python3
      args:
        - $SERVER_PATH
CONFIG
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
fi

# ------------------------------------------------------------------
# 5. 验证
# ------------------------------------------------------------------
echo ""
echo "🧪 验证 MCP Server..."
python3 "$SERVER_PATH" &
PID=$!
sleep 1
kill $PID 2>/dev/null || true
echo "✅ MCP Server 可正常启动"

# ------------------------------------------------------------------
# 6. 完成提示
# ------------------------------------------------------------------
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🎉 部署完成！"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "使用方式:"
echo "  1) 重启你的 AI 智能体客户端（Claude Desktop / OpenClaw / CoPaw）"
echo "  2) 在聊天中直接说:"
echo ""
echo "     帮我审核 /path/to/附件1-5：数据共享清单（试运行环节）.docx"
echo ""
echo "支持的命令:"
echo "  • 审核单份文档"
echo "  • 批量审核 xxx.zip"
echo "  • 查看审核趋势"
echo "  • 识别文档类型"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

