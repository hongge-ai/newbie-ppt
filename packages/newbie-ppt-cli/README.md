# newbie-ppt (CLI & MCP Launcher)

Thin, zero-dependency Node.js launcher for **Newbie PPT (牛鼻 PPT)**.

## Quick Start

```bash
# 1. One-time setup: installs uv, isolated Python 3.14 .venv, Skill + MCP configs, and opens Workbench
npx -y newbie-ppt init

# 2. Daily launch
npx -y newbie-ppt

# 3. Check status / stop background Workbench
npx -y newbie-ppt status
npx -y newbie-ppt stop
```

## Unified MCP Entry (No Local Paths Required)

After `npx -y newbie-ppt init`, any MCP-capable client (Codex, Claude Code, AGY, Trae, Qoder, WorkBuddy, Doubao workspace) connects in under 1 second via:

```json
{
  "mcpServers": {
    "newbie-ppt": {
      "command": "npx",
      "args": ["-y", "newbie-ppt", "mcp"]
    }
  }
}
```
