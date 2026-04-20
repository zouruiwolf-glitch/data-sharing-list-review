#!/usr/bin/env python3
"""
数据共享清单智能审核 — MCP 一键部署脚本（跨平台）

兼容: 小龙虾 OpenClaw / 阿里 CoPaw / Claude Desktop
用法: python3 scripts/install_mcp.py

支持对话式引导：不带参数运行时，会一步步询问用户选择。
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
from pathlib import Path


def get_server_path() -> Path:
    """自动定位 mcp_server.py 的绝对路径。"""
    script_dir = Path(__file__).resolve().parent
    server = script_dir.parent / "mcp_server.py"
    if not server.exists():
        raise FileNotFoundError(f"找不到 mcp_server.py: {server}")
    return server


def check_python() -> str:
    """检查 Python 版本并返回 python3 命令。"""
    for cmd in ("python3", "python"):
        try:
            ver = subprocess.check_output([cmd, "-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"], text=True).strip()
            major, minor = map(int, ver.split("."))
            if major >= 3 and minor >= 9:
                return cmd
        except Exception:
            continue
    print("❌ 需要 Python 3.9+，请先安装。")
    sys.exit(1)


def install_deps(python_cmd: str) -> None:
    """安装 python-docx。"""
    print("📦 安装依赖...")
    subprocess.run([python_cmd, "-m", "pip", "install", "python-docx", "-q"], check=False)
    print("✅ 依赖安装完成")


def detect_platform() -> tuple[str, Path | None]:
    """检测当前已安装的 AI 智能体平台。"""
    system = platform.system()
    home = Path.home()

    # Claude Desktop
    if system == "Darwin":
        p = home / "Library/Application Support/Claude/claude_desktop_config.json"
        if p.exists():
            return "Claude Desktop (macOS)", p
    elif system == "Windows":
        appdata = os.environ.get("APPDATA", "")
        if appdata:
            p = Path(appdata) / "Claude/claude_desktop_config.json"
            if p.exists():
                return "Claude Desktop (Windows)", p

    # OpenClaw
    for config_path in (home / ".clawdbot/clawdbot.json", home / ".xiachat/config.yaml"):
        if config_path.exists():
            return "OpenClaw (小龙虾)", config_path

    # CoPaw
    copaw_config = home / ".copaw/config.yaml"
    if copaw_config.exists():
        return "CoPaw (阿里)", copaw_config

    return "", None


def ask_platform() -> str:
    """交互式询问平台。"""
    print("\n请选择要接入的 AI 智能体平台:")
    print("  1) Claude Desktop")
    print("  2) OpenClaw (小龙虾)")
    print("  3) CoPaw (阿里)")
    print("  4) 仅显示配置片段，手动粘贴")
    choice = input("输入数字 [1-4]: ").strip()
    mapping = {"1": "Claude Desktop", "2": "OpenClaw", "3": "CoPaw", "4": "manual"}
    return mapping.get(choice, "manual")


def write_claude_config(config_path: Path, server_path: Path, python_cmd: str) -> None:
    """写入 Claude Desktop 配置。"""
    if config_path.exists():
        print(f"📝 检测到现有配置: {config_path}")
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        snippet = json.dumps({
            "mcpServers": {
                "data-sharing-review": {
                    "command": python_cmd,
                    "args": [str(server_path)]
                }
            }
        }, indent=2, ensure_ascii=False)
        print(snippet)
        print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
        print("⚠️ 请手动将上述内容合并到你的配置文件中。")
    else:
        config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(config_path, "w", encoding="utf-8") as f:
            json.dump({
                "mcpServers": {
                    "data-sharing-review": {
                        "command": python_cmd,
                        "args": [str(server_path)]
                    }
                }
            }, f, indent=2, ensure_ascii=False)
        print(f"✅ 配置已写入: {config_path}")


def write_yaml_config(platform_name: str, config_path: Path | None, server_path: Path, python_cmd: str) -> None:
    """写入 OpenClaw / CoPaw YAML 配置片段。"""
    print(f"📝 {platform_name} 配置片段:")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"mcp:")
    print(f"  servers:")
    print(f"    data-sharing-review:")
    print(f"      command: {python_cmd}")
    print(f"      args:")
    print(f"        - {server_path}")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    if config_path and config_path.exists():
        print(f"⚠️ 请手动将上述内容合并到: {config_path}")
    else:
        print("⚠️ 请将上述内容粘贴到你的平台配置文件中。")


def verify_server(server_path: Path, python_cmd: str) -> None:
    """验证 MCP Server 可以正常启动。"""
    print("\n🧪 验证 MCP Server...")
    proc = subprocess.Popen(
        [python_cmd, str(server_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        # 发送 initialize 请求
        init_req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}) + "\n"
        proc.stdin.write(init_req)
        proc.stdin.flush()
        # 读取响应
        response = proc.stdout.readline()
        if response:
            data = json.loads(response)
            if "result" in data:
                name = data["result"].get("serverInfo", {}).get("name", "unknown")
                ver = data["result"].get("serverInfo", {}).get("version", "unknown")
                print(f"✅ MCP Server 响应正常 ({name} v{ver})")
            else:
                print("✅ MCP Server 可正常启动")
        else:
            print("⚠️ 无法读取响应，但进程已启动")
    except Exception as exc:
        print(f"⚠️ 验证过程出现警告: {exc}")
    finally:
        proc.terminate()
        proc.wait()


def main() -> int:
    print("🦞 数据共享清单智能审核 — MCP 一键部署\n")

    server_path = get_server_path()
    python_cmd = check_python()
    print(f"✅ Python: {python_cmd}")
    print(f"✅ Server: {server_path}")

    install_deps(python_cmd)

    platform_name, config_path = detect_platform()
    if not platform_name:
        platform_name = ask_platform()
        config_path = None
    else:
        print(f"🔧 检测到平台: {platform_name}")

    if "Claude" in platform_name:
        write_claude_config(config_path or Path.home() / "claude_config.json", server_path, python_cmd)
    elif platform_name in ("OpenClaw (小龙虾)", "CoPaw (阿里)", "manual"):
        write_yaml_config(platform_name, config_path, server_path, python_cmd)
    else:
        # 全部输出
        print("\n📋 Claude Desktop 配置:")
        print(json.dumps({
            "mcpServers": {
                "data-sharing-review": {
                    "command": python_cmd,
                    "args": [str(server_path)]
                }
            }
        }, indent=2, ensure_ascii=False))
        print("\n📋 OpenClaw / CoPaw 配置:")
        print(f"mcp:\n  servers:\n    data-sharing-review:\n      command: {python_cmd}\n      args:\n        - {server_path}")

    verify_server(server_path, python_cmd)

    print("\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("🎉 部署完成！")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print("\n使用方式:")
    print("  1) 重启你的 AI 智能体客户端")
    print("  2) 在聊天中直接说:")
    print("")
    print('     帮我审核 /path/to/附件1-5：数据共享清单（试运行环节）.docx')
    print("")
    print("支持的命令:")
    print("  • 审核单份文档          • 批量审核 xxx.zip")
    print("  • 查看审核趋势          • 识别文档类型")
    print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
