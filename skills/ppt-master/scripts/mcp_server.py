#!/usr/bin/env python3
"""Xiaobai PPT - MCP stdio transport for the repository Workbench.

Usage: uv run python scripts/mcp_server.py
"""

import argparse
import json
import logging
import sys
import urllib.error
import urllib.request
from pathlib import Path

from workbench import server
from workbench.mcp_protocol import error


def endpoint(projects):
    lock = server._read_lock(server._workbench_dir(projects) / server.LOCK_FILE_NAME)
    if lock and server._process_alive(server._lock_pid(lock)):
        try:
            base = server._server_url(server._validate_port(lock.get('port')))
            with urllib.request.urlopen(base + '/api/health', timeout=3) as response:
                info = json.load(response)
            if (isinstance(info, dict) and info.get('projects_root') == str(projects)
                    and info.get('pid') == server._lock_pid(lock)):
                return base + '/mcp'
        except (OSError, ValueError):
            pass
    _, port, _ = server._launch_background_server(
        projects, preferred_port=server.DEFAULT_PORT, exact_port=False, idle_timeout=0, open_browser=False)
    return server._server_url(port, '/mcp')


def post(url, line, headers):
    req = urllib.request.Request(url, data=line, headers=headers)
    try:
        return urllib.request.urlopen(req, timeout=60)
    except urllib.error.HTTPError as exc:
        return exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--projects-root', type=Path, default=server.DEFAULT_PROJECTS_ROOT)
    args = parser.parse_args()
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    projects = args.projects_root.resolve()
    url = endpoint(projects)
    session = None
    for line in sys.stdin.buffer:
        if not line.strip():
            continue
        ident = None
        try:
            message = json.loads(line)
            if isinstance(message, dict):
                ident = message.get('id')
            headers = {'Content-Type': 'application/json', 'Accept': 'application/json, text/event-stream'}
            if session:
                headers['Mcp-Session-Id'] = session
            try:
                response = post(url, line, headers)
            except OSError:
                url = endpoint(projects)
                response = post(url, line, headers)
            with response:
                session = response.headers.get('Mcp-Session-Id', session)
                if response.status == 202:
                    continue
                result = json.load(response)
        except (UnicodeError, ValueError):
            result = error(-32700, 'Parse error')
        except OSError as exc:
            logging.error('Workbench connection failed: %s', exc)
            result = error(-32603, 'Workbench unavailable', ident)
        print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == '__main__':
    main()
