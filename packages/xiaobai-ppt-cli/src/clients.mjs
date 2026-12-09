import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { IS_WIN, skillDirPath } from './env.mjs';

export function buildMcpEntry({ homeDir, mode = 'npx' } = {}) {
  const env = homeDir ? { XIAOBAI_PPT_HOME: homeDir } : undefined;
  if (mode === 'npx') {
    const entry = {
      command: IS_WIN ? 'npx.cmd' : 'npx',
      args: ['-y', 'xiaobai-ppt', 'mcp'],
    };
    if (env) entry.env = env;
    return entry;
  }
  const entry = {
    command: 'uv',
    args: ['--directory', path.join(homeDir, 'app'), 'run', 'python', 'skills/ppt-master/scripts/mcp_server.py'],
  };
  return entry;
}

function backupOnce(filePath) {
  if (!fs.existsSync(filePath)) return;
  const bak = `${filePath}.bak`;
  if (!fs.existsSync(bak)) {
    fs.copyFileSync(filePath, bak);
  }
}

export function upsertJsonMcpConfig(configPath, serverName, entry) {
  fs.mkdirSync(path.dirname(configPath), { recursive: true });
  let data = {};
  if (fs.existsSync(configPath)) {
    const raw = fs.readFileSync(configPath, 'utf8').trim();
    if (raw) {
      data = JSON.parse(raw);
      if (typeof data !== 'object' || data === null || Array.isArray(data)) {
        throw new Error(`配置文件格式不是 JSON 对象：${configPath}`);
      }
    }
    backupOnce(configPath);
  }
  if (!data.mcpServers || typeof data.mcpServers !== 'object' || Array.isArray(data.mcpServers)) {
    data.mcpServers = {};
  }
  data.mcpServers[serverName] = entry;
  fs.writeFileSync(configPath, `${JSON.stringify(data, null, 2)}\n`, 'utf8');
  return configPath;
}

function tomlString(value) {
  return JSON.stringify(String(value));
}

function renderCodexTomlBlock(serverName, entry) {
  const lines = [`[mcp_servers.${serverName}]`];
  lines.push(`command = ${tomlString(entry.command)}`);
  lines.push(`args = [${entry.args.map(tomlString).join(', ')}]`);
  if (entry.env && Object.keys(entry.env).length > 0) {
    lines.push('');
    lines.push(`[mcp_servers.${serverName}.env]`);
    for (const [k, v] of Object.entries(entry.env)) {
      lines.push(`${k} = ${tomlString(v)}`);
    }
  }
  return lines.join('\n');
}

export function upsertCodexTomlConfig(configPath, serverName, entry) {
  fs.mkdirSync(path.dirname(configPath), { recursive: true });
  let existing = '';
  if (fs.existsSync(configPath)) {
    existing = fs.readFileSync(configPath, 'utf8');
    backupOnce(configPath);
  }
  const block = renderCodexTomlBlock(serverName, entry);
  // Remove existing [mcp_servers.<name>] and [mcp_servers.<name>.env] sections safely.
  const sectionRe = new RegExp(
    `^\\[mcp_servers\\.${serverName.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}(?:\\.env)?\\][\\s\\S]*?(?=^\\[|\\Z)`,
    'gm',
  );
  const cleaned = existing.replace(sectionRe, '').trimEnd();
  const next = cleaned ? `${cleaned}\n\n${block}\n` : `${block}\n`;
  fs.writeFileSync(configPath, next, 'utf8');
  return configPath;
}

export function linkOrCopySkill(sourceSkillDir, targetSkillDir) {
  if (!fs.existsSync(sourceSkillDir)) {
    throw new Error(`找不到 Skill 目录：${sourceSkillDir}`);
  }
  fs.mkdirSync(path.dirname(targetSkillDir), { recursive: true });
  if (fs.existsSync(targetSkillDir)) {
    const stat = fs.lstatSync(targetSkillDir);
    if (stat.isSymbolicLink()) {
      const current = fs.readlinkSync(targetSkillDir);
      if (path.resolve(path.dirname(targetSkillDir), current) === path.resolve(sourceSkillDir)) {
        return { action: 'unchanged', target: targetSkillDir };
      }
      fs.unlinkSync(targetSkillDir);
    } else {
      fs.rmSync(targetSkillDir, { recursive: true, force: true });
    }
  }
  try {
    fs.symlinkSync(sourceSkillDir, targetSkillDir, IS_WIN ? 'junction' : 'dir');
    return { action: 'linked', target: targetSkillDir };
  } catch {
    fs.cpSync(sourceSkillDir, targetSkillDir, { recursive: true });
    return { action: 'copied', target: targetSkillDir };
  }
}

export function detectClientTargets(userHome = os.homedir()) {
  const targets = [
    {
      id: 'agy',
      label: 'Antigravity (AGY)',
      rootDir: path.join(userHome, '.gemini'),
      mcpPath: path.join(userHome, '.gemini', 'config', 'mcp_config.json'),
      mcpFormat: 'json',
      skillDir: path.join(userHome, '.gemini', 'config', 'skills', 'ppt-master'),
    },
    {
      id: 'codex',
      label: 'Codex',
      rootDir: path.join(userHome, '.codex'),
      mcpPath: path.join(userHome, '.codex', 'config.toml'),
      mcpFormat: 'toml',
      skillDir: path.join(userHome, '.codex', 'skills', 'ppt-master'),
    },
    {
      id: 'claude-code',
      label: 'Claude Code',
      rootDir: path.join(userHome, '.claude'),
      mcpPath: path.join(userHome, '.claude.json'),
      mcpFormat: 'json',
      skillDir: path.join(userHome, '.claude', 'skills', 'ppt-master'),
    },
    {
      id: 'workbuddy',
      label: 'WorkBuddy',
      rootDir: path.join(userHome, '.workbuddy'),
      mcpPath: path.join(userHome, '.workbuddy', 'mcp.json'),
      mcpFormat: 'json',
      skillDir: path.join(userHome, '.workbuddy', 'skills', 'ppt-master'),
    },
    {
      id: 'trae',
      label: 'Trae',
      rootDir: path.join(userHome, '.trae'),
      mcpPath: path.join(userHome, '.trae', 'mcp.json'),
      mcpFormat: 'json',
      skillDir: path.join(userHome, '.trae', 'skills', 'ppt-master'),
    },
    {
      id: 'qoder',
      label: 'Qoder',
      rootDir: path.join(userHome, '.qoder'),
      mcpPath: path.join(userHome, '.qoder', 'mcp.json'),
      mcpFormat: 'json',
      skillDir: path.join(userHome, '.qoder', 'skills', 'ppt-master'),
    },
  ];
  return targets.map((t) => ({
    ...t,
    detected: fs.existsSync(t.rootDir),
  }));
}

export function configureDetectedClients({ appDir, homeDir, userHome = os.homedir(), mcpMode = 'npx' }) {
  const sourceSkill = skillDirPath(appDir);
  const entry = buildMcpEntry({ homeDir, mode: mcpMode });
  const results = [];

  for (const client of detectClientTargets(userHome)) {
    if (!client.detected) continue;
    const item = { id: client.id, label: client.label, mcp: null, skill: null, error: null };
    try {
      if (client.mcpFormat === 'json') {
        item.mcp = upsertJsonMcpConfig(client.mcpPath, 'xiaobai-ppt', entry);
      } else if (client.mcpFormat === 'toml') {
        item.mcp = upsertCodexTomlConfig(client.mcpPath, 'xiaobai-ppt', entry);
      }
      if (client.skillDir) {
        item.skill = linkOrCopySkill(sourceSkill, client.skillDir);
      }
    } catch (err) {
      item.error = err.message;
    }
    results.push(item);
  }
  return results;
}
