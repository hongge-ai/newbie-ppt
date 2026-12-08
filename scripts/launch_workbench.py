"""Launch or inspect the local Workbench after platform-specific uv setup."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[1]
SERVER = ROOT / "skills/ppt-master/scripts/workbench/server.py"
LOCK = ROOT / "projects/.workbench/workbench.lock"


def healthy_url() -> str | None:
    try:
        lock = json.loads(LOCK.read_text(encoding="utf-8"))
        port = lock["port"]
        if type(port) is not int or not 1 <= port <= 65535:
            return None
        url = f"http://127.0.0.1:{port}"
        with build_opener(ProxyHandler({})).open(url + "/api/health", timeout=2) as response:
            health = json.load(response)
            if (response.status == 200 and health["service"] == "workbench"
                    and health["pid"] == lock["pid"] and Path(health["repo_root"]) == ROOT):
                return url
    except (KeyError, TypeError, ValueError, OSError, URLError):
        pass
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-only", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--uv", default="uv")
    args = parser.parse_args()
    url = healthy_url()
    if not url and args.check_only:
        print("Workbench 尚未就绪。")
        return 0
    if not url:
        command = [args.uv, "run", "--no-sync", "python", str(SERVER), "--daemon", "--service-only", "--no-browser"]
        subprocess.run(command, cwd=ROOT, check=False)
        url = healthy_url()
        if not url:
            print("Workbench 启动失败，请查看 projects/.workbench 下的日志并重试。", file=sys.stderr)
            return 1
    print(f"Workbench 已就绪：{url}\nMCP Streamable HTTP：{url}/mcp")
    print("打开工作台即可复制 Codex、Claude Code、AGY、Trae、Qoder、WorkBuddy 和豆包工作台的 MCP 配置。")
    if not args.no_browser and not args.check_only:
        try:
            if os.name == "nt":
                os.startfile(url)
            else:
                opener = "open" if sys.platform == "darwin" else "xdg-open"
                subprocess.run([opener, url], check=True)
        except (OSError, subprocess.CalledProcessError):
            print("请复制上方 Workbench 地址，在浏览器中打开。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
