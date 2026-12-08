"""Exercise Workbench polling and recovery with the browser entry point in Node."""

import shutil
import subprocess
import unittest
from pathlib import Path


class WorkbenchPollingTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node is required for the Workbench UI')
    def test_reconnect_confirm_and_recover(self):
        script = Path(__file__).resolve().parents[1] / 'workbench/static/app.js'
        harness = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const timers = new Map(), nodes = new Map();
function node(key) {
  if (!nodes.has(key)) nodes.set(key, {
    isConnected: true, classList: {remove() {}}, addEventListener() {},
    querySelector: node, querySelectorAll() { return []; }
  });
  return nodes.get(key);
}
let status = 'submitted', offline = false, version = '1-6', copied;
const task = {task_id: 'example-task', example_id: 'demo'};
const window = {addEventListener() {}, setTimeout() {}, clearInterval(id) { timers.delete(id); },
  setInterval(fn, ms) { timers.set(ms, fn); return ms; }};
const document = {getElementById: node, querySelector: node, querySelectorAll: () => []};
async function fetch(path) {
  let value = {};
  if (path.endsWith('/tasks')) value = {tasks: []};
  if (path.endsWith(task.task_id)) {
    if (offline) throw Error('network failure');
    value = {...task, status};
  }
  if (path.includes('/progress?')) value = {
    status, agent_hint: '请通过 MCP 继续 example-task', runtime: {slug: 'demo', error: {message: 'Traceback'}},
    outline: {status: 'confirmed'}, slides: [{name: 'P01.svg'}],
    page_preview: {pages: [{name: 'P01.svg', number: 1, svg_version: version}]}
  };
  return {ok: true, text: async () => JSON.stringify(value)};
}
const navigator = {clipboard: {writeText: async text => { copied = text; }}};
vm.runInNewContext(fs.readFileSync(process.argv[1], 'utf8'), {
  window, document, navigator, fetch, location: {hash: '#/task/example-task'}, URLSearchParams
});
const flush = () => new Promise(resolve => setImmediate(resolve));
(async () => {
  await flush();
  offline = true;
  await timers.get(4000)();
  offline = false;
  status = 'processing';
  await timers.get(4000)();
  await flush();
  assert.match(node('#pane').innerHTML, /P01.svg\?v=1-6/);
  version = '1-8';
  await timers.get(2000)();
  assert.match(node('#pane').innerHTML, /P01.svg\?v=1-8/);
  for (status of ['interrupted', 'failed']) {
    await timers.get(2000)();
    assert.match(node('#pane').innerHTML, /复制继续制作提示/);
    assert.doesNotMatch(node('#pane').innerHTML, /Traceback/);
    await node('[data-resume]').onclick();
    assert.match(copied, /MCP.*example-task/);
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
"""
        subprocess.run(['node', '-e', harness, str(script)], check=True, timeout=15)
