# xiaobai-ppt (CLI & MCP Launcher)

Thin, zero-dependency Node.js launcher for **Xiaobai PPT (小白 PPT)**.

## Quick Start

```bash
# 1. One-time setup: installs uv, isolated Python 3.14 .venv, Skill + MCP configs, and opens Workbench
npx -y xiaobai-ppt init

# 2. Daily launch
npx -y xiaobai-ppt

# 3. Check status / stop background Workbench
npx -y xiaobai-ppt status
npx -y xiaobai-ppt stop
```

## Unified MCP Entry (No Local Paths Required)

After `npx -y xiaobai-ppt init`, any MCP-capable client (Codex, Claude Code, AGY, Trae, Qoder, WorkBuddy, Doubao workspace) connects in under 1 second via:

```json
{
  "mcpServers": {
    "xiaobai-ppt": {
      "command": "npx",
      "args": ["-y", "xiaobai-ppt", "mcp"]
    }
  }
}
```
