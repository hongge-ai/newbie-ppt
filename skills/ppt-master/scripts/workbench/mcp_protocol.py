#!/usr/bin/env python3
"""PPT Master - Local MCP protocol and Workbench tool bindings."""

import hashlib
import json
import secrets
from pathlib import Path
from urllib.parse import quote, urlsplit

from flask import jsonify, request

import agent_bridge
from confirm_ui.outline_store import publish_outline, read_outline_view
from project_management.cli import ProjectManager

VERSIONS = ('2025-03-26', '2024-11-05')
TYPES = {'string': str, 'boolean': bool, 'object': dict, 'integer': int}
TASK = {'task_id': 'string'}
# Description, argument types and required arguments drive discovery and validation.
TOOLS = {
    'workbench_status': ('Inspect the running Workbench and optionally open its page.', {'open_browser': 'boolean'}, ()),
    'list_examples': ('Browse curated example previews.', {}, ()),
    'list_tasks': ('Read recent task summaries.', {}, ()),
    'get_task': ('Read the task, uploads, progress, outline, inbox and exports.', TASK, ('task_id',)),
    'create_task': ('Select a gallery example and create a task; submits by default.',
                    {'example_id': 'string', 'topic': 'string', 'display_title': 'string',
                     'params': 'object', 'submit': 'boolean'}, ('example_id', 'topic')),
    'claim_task': ('Claim a submitted task and bind its project to this session.', TASK, ('task_id',)),
    'finish_task': ('Finish a claimed run as done (default) or failed and list its exports.',
                    {**TASK, 'status': 'string', 'summary': 'string', 'error': 'string'}, ('task_id',)),
    'submit_outline': ('Publish the outline for user review.', {**TASK, 'markdown': 'string'}, ('task_id', 'markdown')),
    'get_outline_status': ('Read outline markdown, review status and comments.', TASK, ('task_id',)),
    'report_progress': ('Report a runtime stage, completed units or message.',
                        {**TASK, 'stage': 'string', 'done': 'integer', 'total': 'integer',
                         'unit': 'string', 'message': 'string'}, ('task_id',)),
    'ask_user': ('Post a blocking inbox question. Read its answer with get_task.',
                 {**TASK, 'question': 'string'}, ('task_id', 'question')),
    'get_exports': ('List exported presentations and preview links.', TASK, ('task_id',)),
}


def error(code, message, ident=None):
    return {'jsonrpc': '2.0', 'id': ident, 'error': {'code': code, 'message': message}}


def dispatch(msg, call_tool):
    if isinstance(msg, list):
        if not msg:
            return error(-32600, 'Empty batch')
        responses = []
        for item in msg:
            reply = dispatch(item, call_tool) if isinstance(item, dict) else error(-32600, 'Invalid Request')
            if reply is not None:
                responses.append(reply)
        return responses or None
    if not isinstance(msg, dict) or msg.get('jsonrpc') != '2.0' or not isinstance(msg.get('method'), str):
        return error(-32600, 'Invalid Request')
    ident = msg.get('id')
    if 'id' not in msg:
        return None
    if type(ident) not in (str, int):
        return error(-32600, 'Invalid request id')
    method = msg['method']
    params = msg.get('params', {})
    if not isinstance(params, dict):
        return error(-32602, 'Expected named parameters', ident)
    if method == 'initialize':
        version = params.get('protocolVersion')
        result = {'protocolVersion': version if version in VERSIONS else VERSIONS[0],
                  'capabilities': {'tools': {}}, 'serverInfo': {'name': 'newbie-ppt', 'version': '1.0'}}
    elif method == 'ping':
        result = {}
    elif method == 'tools/list':
        result = {'tools': [
            {'name': name, 'description': desc, 'inputSchema': {
                'type': 'object', 'properties': {k: {'type': t} for k, t in fields.items()},
                'required': list(required), 'additionalProperties': False}}
            for name, (desc, fields, required) in TOOLS.items()]}
    elif method == 'tools/call':
        name = params.get('name')
        args = params.get('arguments', {})
        if not isinstance(name, str) or name not in TOOLS or not isinstance(args, dict):
            return error(-32602, 'Unknown tool or invalid arguments', ident)
        _, fields, required = TOOLS[name]
        try:
            if any(k not in fields or (k != 'example_id' and type(v) is not TYPES[fields[k]])
                   for k, v in args.items()):
                raise ValueError('Unexpected argument or incorrect argument type')
            for key in required:
                if key not in args and name != 'create_task':
                    raise ValueError(f'Missing required argument: {key}')
            value = call_tool(name, args)
            result = {'content': [{'type': 'text', 'text': json.dumps(value, ensure_ascii=False)}]}
        except (ValueError, OSError, agent_bridge.BridgeError) as exc:
            result = {'isError': True, 'content': [{'type': 'text', 'text': str(exc)}]}
    else:
        return error(-32601, 'Method not found', ident)
    return {'jsonrpc': '2.0', 'id': ident, 'result': result}


def mount(app, projects, lock, server):
    sessions = set()

    def run(name, args, session):
        base = request.host_url.rstrip('/')
        if name == 'workbench_status':
            if args.get('open_browser'):
                server._open_browser_async(base)
            return dict(running=True, url=base, port=urlsplit(base).port or 80, mcp_http_url=base + '/mcp',
                        repo_root=str(server._repo_root(projects)), task_count=server._count_tasks(server._tasks_dir(projects)))
        if name == 'list_tasks':
            return {'tasks': server._list_task_summaries(projects)}
        if name == 'list_examples':
            return {'examples': [dict(id=e['id'], title=e['title'], style=e['category'], canvas=e['canvas'],
                                      slide_count=len(e['pages']), preview_url=f"{base}/static/examples/{e['id']}/01.webp")
                                 for e in server._examples().values()]}
        if name == 'create_task':
            catalog = server._examples()
            if not isinstance(args.get('example_id'), str) or args['example_id'] not in catalog:
                raise ValueError(f"Select an example at {base}/#/new. Valid IDs: {', '.join(catalog)}")
            if 'topic' not in args:
                raise ValueError('Missing required argument: topic')
            if args.get('submit', True) and not args['topic'].strip():
                raise ValueError('A submitted task needs a topic')
            task = server._create_task_record(projects, catalog[args['example_id']], args)
            if args.get('submit', True):
                server._submit_task_record(task, server._task_dir_path(projects, task['task_id']))
            return {'task_id': task['task_id']}

        tid = args['task_id']
        if not server.TASK_ID_RE.fullmatch(tid):
            raise ValueError('Invalid task ID')
        path = 'tasks/' + tid
        url = base + '/#/task/' + tid
        task_dir = server._task_dir_path(projects, tid)
        task = server._normalize_task(server._read_json_object(task_dir / server.TASK_FILE_NAME))
        runtime = server._runtime_index(projects).get(tid)
        project = Path(runtime['project_dir']) if runtime else None
        status = server._derived_state(task, runtime)
        assignment = server._assignment_for(projects, tid) or {}
        if project and assignment.get('agent_id') == session and status == 'processing':
            heartbeat = agent_bridge.parse_iso(runtime['view'].get('heartbeat_at'))
            if heartbeat and (agent_bridge.utc_now() - heartbeat).total_seconds() >= agent_bridge.LEASE_TTL_SECONDS / 2:
                agent_bridge.beat(project)
        outline = None
        if name in ('get_task', 'get_outline_status', 'submit_outline'):
            outline = read_outline_view(project) if project else dict(status='missing', markdown='', pending_revision=None)
        if name == 'get_outline_status':
            return outline
        if name == 'finish_task':
            if assignment.get('agent_id') != session or not project:
                raise ValueError('Claim this task first')
            outcome = args.get('status', 'done')
            if outcome not in ('done', 'failed'):
                raise ValueError('Expected status done or failed')
            if args.get('summary'):
                agent_bridge.say(project, args['summary'])
            if outcome == 'failed' and args.get('error'):
                agent_bridge.fail_run(project, 'task_failed', args['error'])
            agent_bridge.end_run(project, outcome)
            runtime = server._runtime_index(projects)[tid]
        if name in ('get_task', 'get_exports', 'finish_task'):
            progress = server._task_progress_payload(task, runtime)
            exports = [dict(item, url=f"{base}/api/{path}/exports/{quote(item['name'])}", preview_url=url + '/preview')
                       for item in progress['exports']]
            if name == 'get_exports':
                return {'exports': exports}
            if name == 'finish_task':
                return dict(runtime=progress['runtime'], exports=exports)
            return dict(task, status=status, assignment=assignment or None, runtime=progress['runtime'],
                        uploads_present=server._uploads_listing(task_dir), progress=progress, outline=outline,
                        inbox=progress['requests'], exports=exports)
        if name == 'claim_task':
            if not task.get('submitted_at') or status in ('done', 'failed'):
                raise ValueError('Claim an unfinished submitted task')
            if assignment.get('agent_id') != session and (assignment or project) and status != 'interrupted':
                raise ValueError('Task already claimed')
            if not project:
                project = ProjectManager(projects).init_project(tid, task['params']['canvas'])
                agent_bridge.start_run(Path(project), task=tid, surface='web')
            elif status == 'interrupted':
                lease = agent_bridge.Paths(project).lease
                agent_bridge.start_run(project, task=tid, surface='web', resume=lease.is_file())
            server.write_json_atomic(server._assignments_dir(projects) / (tid + '.json'),
                                     dict(task_id=tid, agent_id=session, transport='mcp', phase='accepted'))
            return dict(project_dir=str(project), task_url=url)
        if assignment.get('agent_id') != session or not project:
            raise ValueError('Claim this task first')
        project = Path(project)
        if name == 'submit_outline':
            if outline['status'] == 'confirmed':
                raise ValueError('Outline already confirmed')
            return dict(publish_outline(project, args['markdown']), task_url=url)
        if name == 'ask_user':
            if not args['question'].strip():
                raise ValueError('Supply a question')
            item = agent_bridge.open_request(project, kind='text', title=args['question'])
            return dict(request_id=item['id'], task_url=url)
        if not any(k in args for k in ('stage', 'done', 'message')):
            raise ValueError('Supply a stage, progress count or message')
        if ('total' in args or 'unit' in args) and 'done' not in args:
            raise ValueError('Supply done with total or unit')
        if 'done' in args and not 0 <= args['done'] <= args.get('total', args['done']):
            raise ValueError('Expected 0 <= done <= total')
        if 'stage' in args:
            agent_bridge.enter_stage(project, args['stage'])
        if 'done' in args:
            agent_bridge.set_progress(project, args['done'], args.get('total'), args.get('unit', 'page'))
        if 'message' in args:
            agent_bridge.say(project, args['message'])
        return server._runtime_summary(server._runtime_index(projects)[tid])

    @app.post('/mcp')
    def mcp():
        try:
            message = json.loads(request.get_data())
        except (UnicodeError, ValueError):
            return jsonify(error(-32700, 'Parse error')), 400
        session = request.headers.get('Mcp-Session-Id')
        initialize = isinstance(message, dict) and message.get('method') == 'initialize'
        if initialize:
            session = secrets.token_urlsafe(24)
        elif session and session not in sessions:
            return jsonify(error(-32000, 'Unknown session')), 404

        def invoke(name, args):
            if not session and name in ('claim_task', 'finish_task', 'report_progress', 'submit_outline', 'ask_user'):
                raise ValueError('Initialize and send the returned Mcp-Session-Id')
            with lock:
                claim_id = hashlib.sha256(session.encode()).hexdigest() if session else None
                return run(name, args, claim_id)

        try:
            result = dispatch(message, invoke)
        except Exception:
            app.logger.exception('MCP dispatcher failed')
            ident = message.get('id') if isinstance(message, dict) else None
            return jsonify(error(-32603, 'Internal error', ident)), 500
        if result is None:
            return '', 202
        response = jsonify(result)
        if initialize and 'result' in result:
            sessions.add(session)
            response.headers['Mcp-Session-Id'] = session
        return response
