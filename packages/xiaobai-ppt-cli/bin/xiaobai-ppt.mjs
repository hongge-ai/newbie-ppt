#!/usr/bin/env node
import fs from 'node:fs';
import readline from 'node:readline';
import { spawn } from 'node:child_process';
import {
  appDirFor,
  buildUvEnv,
  findUv,
  isAppReady,
  mcpScriptPath,
  readWorkbenchHealth,
  resolveHomeDir,
  venvPythonPath,
} from '../src/env.mjs';
import { configureDetectedClients, detectClientTargets } from '../src/clients.mjs';
import {
  ensureUv,
  startWorkbenchDaemon,
  stopWorkbenchDaemon,
  syncAppSource,
  syncPythonVenv,
} from '../src/install.mjs';

function parseArgs(argv) {
  const args = { command: 'start', flags: {} };
  const positional = [];
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (token === '-h' || token === '--help') {
      args.flags.help = true;
    } else if (token === '--core') {
      args.flags.core = true;
    } else if (token === '--no-browser') {
      args.flags.noBrowser = true;
    } else if (token === '--no-clients') {
      args.flags.noClients = true;
    } else if (token === '--dir' && i + 1 < argv.length) {
      args.flags.dir = argv[++i];
    } else if (token === '--source' && i + 1 < argv.length) {
      args.flags.source = argv[++i];
    } else if (token === '--mcp-mode' && i + 1 < argv.length) {
      args.flags.mcpMode = argv[++i];
    } else if (!token.startsWith('-')) {
      positional.push(token);
    } else {
      throw new Error(`未知参数：${token}`);
    }
  }
  if (positional.length > 0) {
    args.command = positional[0];
  }
  return args;
}

function printHelp() {
  console.log(`小白 PPT (xiaobai-ppt) — 小白一键安装、工作台启动与统一 MCP 入口

用法：
  npx -y xiaobai-ppt init [选项]     首次一键安装环境、自动配置本机 AI 客户端（Skill + MCP）并打开工作台
  npx -y xiaobai-ppt [start]         启动本地 Workbench 工作台并打开浏览器
  npx -y xiaobai-ppt mcp             作为 stdio MCP Server 运行（供 AI 客户端秒级连接）
  npx -y xiaobai-ppt status          检查安装状态、工作台与已接入的 AI 客户端
  npx -y xiaobai-ppt stop            关闭后台运行的 Workbench 工作台

常用选项：
  --dir <目录>        指定安装根目录（默认：~/.xiaobai-ppt）
  --source <路径/URL> 指定本地仓库路径或镜像地址
  --core              仅安装核心依赖（跳过可选 PDF/媒体组）
  --no-browser        启动后不自动打开浏览器
  --no-clients        init 时不自动写入本机 AI 客户端配置
`);
}

function runMcpUninitializedGuard(homeDir) {
  const rl = readline.createInterface({ input: process.stdin, crlfDelay: Infinity });
  rl.on('line', (line) => {
    if (!line.trim()) return;
    let id = null;
    try {
      const msg = JSON.parse(line);
      if (msg && typeof msg === 'object') {
        if (!('id' in msg)) return; // JSON-RPC notification
        id = msg.id;
      }
    } catch {
      process.stdout.write(
        `${JSON.stringify({ jsonrpc: '2.0', id: null, error: { code: -32700, message: 'Parse error' } })}\n`,
      );
      return;
    }
    const reply = {
      jsonrpc: '2.0',
      id,
      error: {
        code: -32001,
        message: `xiaobai-ppt 尚未初始化（目录：${homeDir}）。请先在终端运行一次：npx -y xiaobai-ppt init`,
      },
    };
    process.stdout.write(`${JSON.stringify(reply)}\n`);
  });
}

function runMcp(homeDir) {
  const appDir = appDirFor(homeDir);
  if (!isAppReady(appDir)) {
    runMcpUninitializedGuard(homeDir);
    return;
  }

  const py = venvPythonPath(appDir);
  const script = mcpScriptPath(appDir);
  const child = spawn(py, [script], {
    cwd: appDir,
    env: buildUvEnv(appDir),
    stdio: 'inherit',
  });
  child.on('exit', (code, signal) => {
    if (signal) process.kill(process.pid, signal);
    process.exit(code ?? 0);
  });
  child.on('error', (err) => {
    console.error(`启动 xiaobai-ppt MCP 失败：${err.message}`);
    process.exit(1);
  });
}

async function runInit(homeDir, flags) {
  const appDir = appDirFor(homeDir);
  console.log('=== 小白 PPT (xiaobai-ppt) 一键初始化 ===');
  console.log(`[1/4] 检测 uv 环境…`);
  const uv = ensureUv();

  console.log(`[2/4] 准备运行目录与隔离 Python 环境…`);
  syncAppSource({ appDir, source: flags.source });
  syncPythonVenv({ uv, appDir, coreOnly: Boolean(flags.core) });

  let clients = [];
  if (!flags.noClients) {
    console.log(`[3/4] 检测本机 AI 客户端并写入 Skill + MCP 配置…`);
    clients = configureDetectedClients({
      appDir,
      homeDir,
      mcpMode: flags.mcpMode || 'npx',
    });
    if (clients.length === 0) {
      console.log('  未检测到已安装的 AI 客户端配置目录，稍后可在工作台页面一键复制 MCP 配置。');
    } else {
      for (const c of clients) {
        if (c.error) {
          console.log(`  [!] ${c.label}：配置未完成（${c.error}）`);
        } else {
          console.log(`  [OK] ${c.label}：MCP 与 Skill 已自动接入`);
        }
      }
    }
  } else {
    console.log(`[3/4] 已跳过本机 AI 客户端自动配置（--no-clients）。`);
  }

  console.log(`[4/4] 启动本地 Workbench 工作台…`);
  const health = await startWorkbenchDaemon({
    appDir,
    openBrowser: !flags.noBrowser,
  });

  console.log('\n初始化完成！');
  console.log(`  工作台地址：${health.url}`);
  console.log(`  MCP HTTP ：${health.mcpHttpUrl}`);
  console.log(`  安装目录  ：${appDir}`);
  console.log('  提示：在已接入的 AI 助手里刷新 MCP 服务后，直接说「帮我做一份 PPT，先看看有哪些示例」即可开始。');
}

async function runStart(homeDir, flags) {
  const appDir = appDirFor(homeDir);
  if (!isAppReady(appDir)) {
    console.error('尚未检测到初始化环境。请先运行一次：\n  npx -y xiaobai-ppt init');
    process.exit(1);
  }
  const health = await startWorkbenchDaemon({
    appDir,
    openBrowser: !flags.noBrowser,
  });
  console.log(`Workbench 已就绪：${health.url}`);
  console.log(`MCP Streamable HTTP：${health.mcpHttpUrl}`);
}

async function runStatus(homeDir) {
  const appDir = appDirFor(homeDir);
  const uv = findUv();
  const ready = isAppReady(appDir);
  const health = ready ? await readWorkbenchHealth(appDir) : null;
  const clients = detectClientTargets();

  console.log('=== 小白 PPT (xiaobai-ppt) 状态检查 ===');
  console.log(`安装目录   ：${homeDir}`);
  console.log(`uv         ：${uv ? `已就绪 (${uv})` : '未安装'}`);
  console.log(`隔离环境   ：${ready ? '已就绪 (.venv)' : '未初始化（运行 npx -y xiaobai-ppt init）'}`);
  console.log(
    `Workbench  ：${health ? `运行中 (${health.url}，任务数 ${health.taskCount})` : '未启动（运行 npx -y xiaobai-ppt start）'}`,
  );
  console.log('检测到的 AI 客户端目录：');
  for (const c of clients) {
    const hasSkill = c.skillDir && fs.existsSync(c.skillDir);
    const hasMcp = c.mcpPath && fs.existsSync(c.mcpPath);
    if (c.detected) {
      console.log(`  - ${c.label}：已检测（MCP 文件：${hasMcp ? '存在' : '未创建'}，Skill：${hasSkill ? '已安装' : '未安装'}）`);
    }
  }
}

async function main() {
  const { command, flags } = parseArgs(process.argv.slice(2));
  if (flags.help || command === 'help') {
    printHelp();
    return;
  }
  const homeDir = resolveHomeDir(flags.dir);

  if (command === 'mcp') {
    runMcp(homeDir);
    return;
  }
  if (command === 'init') {
    await runInit(homeDir, flags);
    return;
  }
  if (command === 'start') {
    await runStart(homeDir, flags);
    return;
  }
  if (command === 'stop') {
    const ok = stopWorkbenchDaemon(appDirFor(homeDir));
    console.log(ok ? 'Workbench 已停止。' : '未检测到正在运行的 Workbench。');
    return;
  }
  if (command === 'status') {
    await runStatus(homeDir);
    return;
  }
  throw new Error(`未知子命令：${command}（运行 xiaobai-ppt --help 查看帮助）`);
}

main().catch((err) => {
  console.error(`错误：${err.message}`);
  process.exit(1);
});
