import fs from 'node:fs';
import path from 'node:path';
import { spawn, spawnSync } from 'node:child_process';
import {
  DEFAULT_PYTHON_MIRROR,
  DEFAULT_REPO_URL,
  IS_WIN,
  buildUvEnv,
  findGit,
  findUv,
  readWorkbenchHealth,
  venvPythonPath,
  workbenchScriptPath,
} from './env.mjs';

const COPY_SKIP = new Set([
  '.git',
  '.venv',
  'projects',
  'scratch',
  'node_modules',
  '__pycache__',
  '.pytest_cache',
]);

export function ensureUv(log = console.log) {
  let uv = findUv();
  if (uv) return uv;

  log('未检测到 uv，正在自动安装 uv（不会影响系统 Python）…');
  if (IS_WIN) {
    const ps = spawnSync(
      'powershell',
      [
        '-NoProfile',
        '-ExecutionPolicy',
        'Bypass',
        '-Command',
        '[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12; irm https://astral.sh/uv/install.ps1 | iex',
      ],
      { stdio: 'inherit' },
    );
    uv = findUv();
    if (!uv && ps.status !== 0) {
      log('在线脚本安装失败，尝试通过 winget 安装 uv…');
      spawnSync('winget', ['install', '--id', 'astral-sh.uv', '-e'], { stdio: 'inherit' });
      uv = findUv();
    }
  } else {
    spawnSync('sh', ['-c', 'curl -LsSf https://astral.sh/uv/install.sh | sh'], {
      stdio: 'inherit',
    });
    uv = findUv();
  }

  if (!uv) {
    throw new Error(
      '自动安装 uv 失败。请检查网络后重试，或手动运行：winget install --id astral-sh.uv（Windows）/ brew install uv（macOS）',
    );
  }
  return uv;
}

function copyRepoTree(srcDir, dstDir) {
  fs.mkdirSync(dstDir, { recursive: true });
  for (const entry of fs.readdirSync(srcDir, { withFileTypes: true })) {
    if (COPY_SKIP.has(entry.name)) continue;
    const src = path.join(srcDir, entry.name);
    const dst = path.join(dstDir, entry.name);
    if (entry.isDirectory()) {
      copyRepoTree(src, dst);
    } else if (entry.isFile()) {
      fs.copyFileSync(src, dst);
    }
  }
}

export function syncAppSource({ appDir, source, log = console.log }) {
  const localSource = source && fs.existsSync(source) ? path.resolve(source) : null;
  if (localSource) {
    log(`正在从本地目录同步运行文件 → ${appDir}`);
    copyRepoTree(localSource, appDir);
    return;
  }

  const repoUrl = source || process.env.XIAOBAI_PPT_REPO_URL || DEFAULT_REPO_URL;
  const git = findGit();
  if (!git) {
    throw new Error('未检测到 git。请先安装 Git（https://git-scm.com/）或通过 --source 指定本地仓库目录。');
  }

  if (fs.existsSync(path.join(appDir, '.git'))) {
    log(`正在更新本地运行环境 → ${appDir}`);
    const pull = spawnSync(git, ['-C', appDir, 'pull', '--ff-only'], { stdio: 'inherit' });
    if (pull.status !== 0) {
      log('自动拉取更新未完成，将继续使用当前已安装版本。');
    }
    return;
  }

  fs.mkdirSync(path.dirname(appDir), { recursive: true });
  log(`正在拉取 xiaobai-ppt 运行文件 → ${appDir}`);
  const clone = spawnSync(git, ['clone', '--depth', '1', repoUrl, appDir], { stdio: 'inherit' });
  if (clone.status !== 0) {
    throw new Error(
      `拉取仓库失败（${repoUrl}）。国内网络可设置环境变量 XIAOBAI_PPT_REPO_URL 指向镜像地址后重试。`,
    );
  }
}

export function syncPythonVenv({ uv, appDir, coreOnly = false, log = console.log }) {
  const args = ['sync'];
  if (!coreOnly) args.push('--all-groups');

  log('正在准备隔离的 Python 3.14 环境与依赖（清华镜像，不污染系统 Python）…');
  const env = buildUvEnv(appDir);
  let run = spawnSync(uv, args, { cwd: appDir, env, stdio: 'inherit' });

  if (run.status !== 0 && !env.UV_PYTHON_INSTALL_MIRROR) {
    log('首次同步未成功，正在切换国内 Python 镜像源重试…');
    const retryEnv = { ...env, UV_PYTHON_INSTALL_MIRROR: DEFAULT_PYTHON_MIRROR };
    run = spawnSync(uv, args, { cwd: appDir, env: retryEnv, stdio: 'inherit' });
  }

  if (run.status !== 0) {
    throw new Error('Python 环境同步失败。请检查网络，或设置 XIAOBAI_PPT_PYTHON_MIRROR 后重试。');
  }
}

export async function startWorkbenchDaemon({ appDir, openBrowser = true, log = console.log }) {
  let health = await readWorkbenchHealth(appDir);
  if (!health) {
    const py = venvPythonPath(appDir);
    const serverPy = workbenchScriptPath(appDir);
    if (!fs.existsSync(py) || !fs.existsSync(serverPy)) {
      throw new Error('运行环境尚未初始化，请先运行：npx -y xiaobai-ppt init');
    }
    log('正在启动本地 Workbench 工作台…');
    const res = spawnSync(py, [serverPy, '--daemon', '--service-only', '--no-browser'], {
      cwd: appDir,
      env: buildUvEnv(appDir),
      stdio: 'inherit',
    });
    if (res.status !== 0) {
      throw new Error('Workbench 启动失败，请查看 projects/.workbench/server.log');
    }
    health = await readWorkbenchHealth(appDir);
  }

  if (!health) {
    throw new Error('Workbench 启动后健康检查未通过，请查看 projects/.workbench/server.log');
  }

  if (openBrowser) {
    openUrl(health.url);
  }
  return health;
}

export function stopWorkbenchDaemon(appDir) {
  const py = venvPythonPath(appDir);
  const serverPy = workbenchScriptPath(appDir);
  if (!fs.existsSync(py) || !fs.existsSync(serverPy)) {
    return false;
  }
  const res = spawnSync(py, [serverPy, '--shutdown'], {
    cwd: appDir,
    env: buildUvEnv(appDir),
    stdio: 'inherit',
  });
  return res.status === 0;
}

export function openUrl(url) {
  try {
    if (IS_WIN) {
      spawn('cmd', ['/c', 'start', '', url], { detached: true, stdio: 'ignore' }).unref();
    } else if (process.platform === 'darwin') {
      spawn('open', [url], { detached: true, stdio: 'ignore' }).unref();
    } else {
      spawn('xdg-open', [url], { detached: true, stdio: 'ignore' }).unref();
    }
  } catch {
    // Best-effort browser open; URL is always printed in console.
  }
}
