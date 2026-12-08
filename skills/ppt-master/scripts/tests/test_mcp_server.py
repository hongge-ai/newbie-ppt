#!/usr/bin/env python3
"""Exercise the MCP wire transports and their shared Workbench state."""

import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from werkzeug.serving import make_server

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))

from workbench import mcp_protocol, server


class McpTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.projects = Path(temp.name) / 'projects'
        self.projects.mkdir()
        self.app = server.create_app(str(self.projects), idle_timeout=0)
        self.client = self.app.test_client()
        self.headers = {}
        self.initialize('2025-03-26')

    def initialize(self, version):
        response = self.client.post('/mcp', json={'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
                                                   'params': {'protocolVersion': version}})
        self.assertEqual(response.json['result']['protocolVersion'], version)
        self.headers = {'Mcp-Session-Id': response.headers['Mcp-Session-Id']}

    def rpc(self, method, **params):
        return self.client.post('/mcp', headers=self.headers, json={
            'jsonrpc': '2.0', 'id': 2, 'method': method, 'params': params}).json

    def tool(self, name, **args):
        result = self.rpc('tools/call', name=name, arguments=args)['result']
        self.assertFalse(result.get('isError'), result)
        return json.loads(result['content'][0]['text'])

    def test_lifecycle(self):
        self.assertEqual(self.rpc('ping')['result'], {})
        names = {t['name'] for t in self.rpc('tools/list')['result']['tools']}
        self.assertEqual(names, set(mcp_protocol.TOOLS))
        example = self.tool('list_examples')['examples'][0]
        tid = self.tool('create_task', example_id=example['id'], topic='City parks')['task_id']
        self.assertEqual(self.tool('get_task', task_id=tid)['status'], 'submitted')
        self.assertEqual(self.tool('list_tasks')['tasks'][0]['task_id'], tid)
        project = Path(self.tool('claim_task', task_id=tid)['project_dir'])
        self.assertEqual(self.tool('claim_task', task_id=tid)['project_dir'], str(project))
        self.assertEqual(self.tool('get_outline_status', task_id=tid)['status'], 'missing')
        text = '# Parks\n\n## Park access\n- More paths'
        self.tool('submit_outline', task_id=tid, markdown=text)
        outline = self.tool('get_outline_status', task_id=tid)
        self.assertEqual(outline['status'], 'ready')
        self.assertEqual(outline['markdown'].strip(), text)
        revised = self.client.post(f'/api/tasks/{tid}/outline/revise', json={'global_note': 'Add counts'})
        self.assertEqual(revised.status_code, 200)
        pending = self.tool('get_outline_status', task_id=tid)
        self.assertEqual(pending['status'], 'revising')
        self.assertEqual(pending['pending_revision']['global_note'], 'Add counts')
        self.tool('submit_outline', task_id=tid, markdown=text + ' for 3 parks')
        self.tool('report_progress', task_id=tid, stage='spec', done=1, total=2, message='Reviewing')
        request_id = self.tool('ask_user', task_id=tid, question='Which park?')['request_id']
        task = self.tool('get_task', task_id=tid)
        self.assertEqual(task['runtime']['stage'], 'spec')
        self.assertEqual(task['inbox'][0]['request']['id'], request_id)
        (project / 'exports').mkdir(exist_ok=True)
        (project / 'exports' / 'parks.pptx').touch()
        export = self.tool('get_exports', task_id=tid)['exports'][0]
        self.assertTrue(export['preview_url'].endswith('/preview'))
        self.assertEqual(export['name'], 'parks.pptx')
        self.client.post(f'/api/tasks/{tid}/outline/confirm', json={})
        denied = self.rpc('tools/call', name='submit_outline', arguments=dict(task_id=tid, markdown='changed'))
        self.assertTrue(denied['result']['isError'])
        owner = self.headers
        self.initialize('2024-11-05')
        denied = self.rpc('tools/call', name='claim_task', arguments={'task_id': tid})
        self.assertTrue(denied['result']['isError'])
        denied = self.rpc('tools/call', name='finish_task', arguments={'task_id': tid})
        self.assertTrue(denied['result']['isError'])
        self.headers = owner
        finished = self.tool('finish_task', task_id=tid, summary='Exported parks.pptx')
        self.assertEqual(finished['runtime']['state'], 'done')
        self.assertEqual(finished['exports'], [export])
        self.assertEqual(self.tool('get_task', task_id=tid)['status'], 'done')

    def test_finish_failed(self):
        example = self.tool('list_examples')['examples'][0]
        tid = self.tool('create_task', example_id=example['id'], topic='Parks')['task_id']
        denied = self.rpc('tools/call', name='finish_task', arguments={'task_id': tid})
        self.assertTrue(denied['result']['isError'])
        project = Path(self.tool('claim_task', task_id=tid)['project_dir'])
        denied = self.rpc('tools/call', name='finish_task', arguments={'task_id': tid, 'status': 'pending'})
        self.assertTrue(denied['result']['isError'])
        self.tool('submit_outline', task_id=tid, markdown='# Parks\n\n## Access\n- Paths')
        self.assertEqual(self.client.post(f'/api/tasks/{tid}/outline/confirm', json={}).status_code, 200)
        confirmed = self.tool('get_outline_status', task_id=tid)
        finished = self.tool('finish_task', task_id=tid, status='failed', error='Export failed')
        self.assertEqual(finished['runtime']['state'], 'failed')
        self.assertEqual(finished['runtime']['error']['message'], 'Export failed')
        self.assertFalse(mcp_protocol.agent_bridge.Paths(project).lease.exists())
        hint = self.client.get(f'/api/tasks/{tid}/progress').json['agent_hint']
        self.assertIn(tid, hint)
        self.assertIn('重新领取', hint)
        self.initialize('2025-03-26')
        self.assertEqual(self.tool('claim_task', task_id=tid)['project_dir'], str(project))
        self.assertEqual(self.tool('get_outline_status', task_id=tid), confirmed)
        self.assertEqual(self.tool('get_task', task_id=tid)['status'], 'processing')

    def test_errors_and_origin(self):
        self.assertEqual(self.client.post('/mcp', data='{').json['error']['code'], -32700)
        self.assertEqual(self.client.post('/mcp', json={}).json['error']['code'], -32600)
        self.assertEqual(self.rpc('tools/call', name='unknown')['error']['code'], -32602)
        for args in ({'topic': 'x'}, {'example_id': 'unknown', 'topic': 'x'}):
            result = self.rpc('tools/call', name='create_task', arguments=args)['result']
            self.assertTrue(result['isError'])
            self.assertIn('bauhaus', result['content'][0]['text'])
            self.assertIn('/#/new', result['content'][0]['text'])
        for key in ('Host', 'Origin'):
            self.assertEqual(self.client.post('/mcp', headers={key: 'https://example.org'}).status_code, 403)

    def test_stdio(self):
        http = make_server('127.0.0.1', 0, self.app)
        thread = threading.Thread(target=http.serve_forever)
        thread.start()
        self.addCleanup(http.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(http.shutdown)
        server.write_json_atomic(server._workbench_dir(self.projects) / server.LOCK_FILE_NAME,
                                 {'pid': os.getpid(), 'port': http.server_port})
        messages = [
            {'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2024-11-05'}},
            {'method': 'notifications/initialized'}, {'id': 2, 'method': 'ping'},
            {'id': 3, 'method': 'tools/list'}, {'id': 4, 'method': 'tools/call',
                                                'params': {'name': 'workbench_status'}},
        ]
        stream = '\n'.join(json.dumps(dict(msg, jsonrpc='2.0')) for msg in messages)
        proc = subprocess.run([sys.executable, str(SCRIPTS / 'mcp_server.py'), '--projects-root', str(self.projects)],
                              input=' \t\n' + stream + '\n{\n\n', capture_output=True, text=True, timeout=20)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        replies = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([r['id'] for r in replies], [1, 2, 3, 4, None])
        self.assertEqual(replies[0]['result']['protocolVersion'], '2024-11-05')
        self.assertEqual(replies[1]['result'], {})
        self.assertIn('finish_task', [tool['name'] for tool in replies[2]['result']['tools']])
        self.assertEqual(json.loads(replies[3]['result']['content'][0]['text'])['port'], http.server_port)
        self.assertEqual(replies[4]['error']['code'], -32700)
