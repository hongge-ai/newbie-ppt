import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import {
  buildMcpEntry,
  configureDetectedClients,
  upsertCodexTomlConfig,
  upsertJsonMcpConfig,
} from '../src/clients.mjs';

const PKG_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const BIN = path.join(PKG_DIR, 'bin', 'xiaobai-ppt.mjs');

function makeTempDir(prefix) {
  return fs.mkdtempSync(path.join(os.tmpdir(), prefix));
}

test('CLI --help exits 0 and prints subcommands', () => {
  const res = spawnSync(process.execPath, [BIN, '--help'], { encoding: 'utf8' });
  assert.equal(res.status, 0);
  assert.match(res.stdout, /xiaobai-ppt init/);
  assert.match(res.stdout, /xiaobai-ppt mcp/);
});

test('mcp subcommand fails fast with JSON-RPC error when uninitialized', () => {
  const tmp = makeTempDir('xiaobai-ppt-uninit-');
  try {
    const req = `${JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'initialize', params: {} })}\n`;
    const res = spawnSync(process.execPath, [BIN, 'mcp', '--dir', tmp], {
      input: req,
      encoding: 'utf8',
      timeout: 5000,
    });
    assert.equal(res.status, 0);
    const reply = JSON.parse(res.stdout.trim());
    assert.equal(reply.jsonrpc, '2.0');
    assert.equal(reply.id, 1);
    assert.equal(reply.error.code, -32001);
    assert.match(reply.error.message, /npx -y xiaobai-ppt init/);
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('upsertJsonMcpConfig preserves existing servers and creates backup', () => {
  const tmp = makeTempDir('xiaobai-ppt-json-');
  try {
    const cfg = path.join(tmp, 'mcp_config.json');
    fs.writeFileSync(
      cfg,
      JSON.stringify({ mcpServers: { existing: { url: 'http://localhost:9999/mcp' } } }, null, 2),
      'utf8',
    );
    upsertJsonMcpConfig(cfg, 'xiaobai-ppt', buildMcpEntry({ homeDir: tmp, mode: 'npx' }));
    const parsed = JSON.parse(fs.readFileSync(cfg, 'utf8'));
    assert.ok(parsed.mcpServers.existing);
    assert.ok(parsed.mcpServers['xiaobai-ppt']);
    assert.deepEqual(parsed.mcpServers['xiaobai-ppt'].args, ['-y', 'xiaobai-ppt', 'mcp']);
    assert.ok(fs.existsSync(`${cfg}.bak`));
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('upsertCodexTomlConfig merges idempotently without losing existing settings', () => {
  const tmp = makeTempDir('xiaobai-ppt-toml-');
  try {
    const cfg = path.join(tmp, 'config.toml');
    fs.writeFileSync(cfg, 'model = "gpt-5"\n\n[mcp_servers.other]\nurl = "http://127.0.0.1:8080/mcp"\n', 'utf8');
    const entry = buildMcpEntry({ homeDir: tmp, mode: 'npx' });
    upsertCodexTomlConfig(cfg, 'xiaobai-ppt', entry);
    upsertCodexTomlConfig(cfg, 'xiaobai-ppt', entry);
    const content = fs.readFileSync(cfg, 'utf8');
    assert.match(content, /model = "gpt-5"/);
    assert.match(content, /\[mcp_servers\.other\]/);
    assert.equal(content.match(/\[mcp_servers\.xiaobai-ppt\]/g)?.length, 1);
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});

test('configureDetectedClients wires both MCP and Skill for detected clients', () => {
  const tmp = makeTempDir('xiaobai-ppt-clients-');
  try {
    const userHome = path.join(tmp, 'user');
    const homeDir = path.join(tmp, 'home');
    const appDir = path.join(homeDir, 'app');
    const skillDir = path.join(appDir, 'skills', 'ppt-master');
    fs.mkdirSync(skillDir, { recursive: true });
    fs.writeFileSync(path.join(skillDir, 'SKILL.md'), '# test skill\n', 'utf8');

    // Simulate AGY + Codex + WorkBuddy installed
    fs.mkdirSync(path.join(userHome, '.gemini'), { recursive: true });
    fs.mkdirSync(path.join(userHome, '.codex'), { recursive: true });
    fs.mkdirSync(path.join(userHome, '.workbuddy'), { recursive: true });

    const results = configureDetectedClients({ appDir, homeDir, userHome, mcpMode: 'npx' });
    assert.equal(results.length, 3);
    for (const r of results) {
      assert.equal(r.error, null);
      assert.ok(fs.existsSync(r.mcp));
      assert.ok(fs.existsSync(path.join(r.skill.target, 'SKILL.md')));
    }
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
