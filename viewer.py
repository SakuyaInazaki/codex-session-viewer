#!/usr/bin/env python3
"""
Codex Session Viewer — Web-based viewer for Codex session history.
Start the server, open the browser, browse your Codex conversations.

Usage:
  python3 viewer.py                  # Start on port 8080, open browser
  python3 viewer.py -p 3000          # Use custom port
  python3 viewer.py --no-open        # Don't open browser automatically
"""

from __future__ import annotations  # keep builtin-generic annotations lazy (Python 3.7+)

import argparse
import json
import os
import re
import sys
import glob
import socket
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, unquote
from datetime import datetime
from typing import Optional


# ─── Session Discovery ───────────────────────────────────────────────────────

def find_session(session_id: str) -> Optional[str]:
    """Find a session JSONL file by session ID (or partial match)."""
    # Search in active sessions (recursive by date)
    sessions_dir = os.path.expanduser("~/.codex/sessions")
    if os.path.isdir(sessions_dir):
        pattern = os.path.join(sessions_dir, "**", f"*{session_id}*.jsonl")
        matches = glob.glob(pattern, recursive=True)
        if matches:
            return matches[0]

    # Search in archived sessions
    archived = os.path.expanduser("~/.codex/archived_sessions")
    if os.path.isdir(archived):
        pattern = os.path.join(archived, f"*{session_id}*.jsonl")
        matches = glob.glob(pattern)
        if matches:
            return matches[0]

    return None


# ─── Session Parsing ─────────────────────────────────────────────────────────

def clean_user_message(msg: str) -> str:
    """Remove Codex's internal wrapper format from user messages."""
    # Pattern: "## My request for Codex:\n<actual message>"
    match = re.search(r'## My request for Codex:\s*\n(.*)', msg, re.DOTALL)
    if match:
        return match.group(1).strip()

    # Pattern: "# Files mentioned by the user:\n...\n## My request for Codex:..."
    if msg.startswith('# Files mentioned'):
        parts = re.split(r'##\s+', msg)
        for part in parts:
            if part.startswith('My request for Codex:'):
                return part.replace('My request for Codex:', '').strip()

    return msg.strip()


def parse_events(filepath: str) -> list[dict]:
    """Parse a session JSONL file and return a list of event dicts."""
    events = []

    with open(filepath, 'r', encoding='utf-8') as f:
        for line in f:
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue

            if obj.get('type') != 'event_msg':
                continue

            ts = obj.get('timestamp', '')
            pt = obj['payload'].get('type')
            msg = obj['payload'].get('message', '').strip()

            if not msg:
                continue

            if pt == 'user_message':
                cleaned = clean_user_message(msg)
                if cleaned:
                    events.append({
                        'timestamp': ts,
                        'role': 'user',
                        'content': cleaned
                    })

            elif pt == 'agent_message':
                phase = obj['payload'].get('phase', '')
                if phase == 'commentary':
                    events.append({
                        'timestamp': ts,
                        'role': 'codex_think',
                        'content': msg
                    })
                elif phase == 'final_answer' or phase == '':
                    events.append({
                        'timestamp': ts,
                        'role': 'codex_reply',
                        'content': msg
                    })

    # Sort by timestamp to ensure correct order
    events.sort(key=lambda e: e['timestamp'])
    return events


def get_session_meta(filepath: str) -> dict:
    """Extract metadata from the first line of a session file."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            first_line = f.readline()
            obj = json.loads(first_line)
            if obj.get('type') == 'session_meta':
                p = obj['payload']
                return {
                    'id': p.get('id', ''),
                    'timestamp': p.get('timestamp', ''),
                    'cwd': p.get('cwd', ''),
                    'model': p.get('model', p.get('base_instructions', {}).get('model', '')),
                    'cli_version': p.get('cli_version', ''),
                    'source': p.get('source', ''),
                    'originator': p.get('originator', ''),
                }
    except Exception:
        pass

    return {'id': os.path.basename(filepath)}


def _extract_thread_name(session_id: str) -> str:
    """Try to find a thread name from session_index.jsonl."""
    index_path = os.path.expanduser("~/.codex/session_index.jsonl")
    if os.path.isfile(index_path):
        try:
            with open(index_path, 'r', encoding='utf-8') as f:
                for line in f:
                    try:
                        entry = json.loads(line)
                        if entry.get('id') == session_id:
                            return entry.get('thread_name', '')
                    except json.JSONDecodeError:
                        continue
        except Exception:
            pass
    return ''


# ─── HTTP Server ─────────────────────────────────────────────────────────────

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


class SessionViewerHandler(BaseHTTPRequestHandler):
    """HTTP request handler for the Codex Session Viewer."""

    def log_message(self, format, *args):
        """Suppress default logging to stderr; use our own format."""
        sys.stderr.write(f"  [{self.log_date_time_string()}] {args[0]}\n")

    def _send_json(self, data, status=200):
        """Send a JSON response."""
        body = json.dumps(data, ensure_ascii=False, indent=2)
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', str(len(body.encode('utf-8'))))
        self.end_headers()
        self.wfile.write(body.encode('utf-8'))

    def _send_html(self, content, status=200):
        """Send an HTML response."""
        body = content.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
        self.end_headers()
        self.wfile.write(body)

    def _read_index(self) -> str:
        """Read index.html from disk (read fresh each request for dev convenience)."""
        index_path = os.path.join(SCRIPT_DIR, 'index.html')
        if not os.path.isfile(index_path):
            return '<h1>Error: index.html not found</h1>'
        with open(index_path, 'r', encoding='utf-8') as f:
            return f.read()

    def do_GET(self):
        """Route GET requests."""
        parsed = urlparse(self.path)
        path = unquote(parsed.path).rstrip('/')

        # Homepage
        if path == '' or path == '/index.html':
            html = self._read_index()
            self._send_html(html)
            return

        # API: session by ID
        if path.startswith('/api/session/'):
            session_id = path.split('/api/session/', 1)[1]

            # Sub-route: /api/session/<id>/meta
            if session_id.endswith('/meta'):
                session_id = session_id[:-5]

            filepath = find_session(session_id)
            if not filepath:
                self._send_json({
                    'error': 'Session not found',
                    'session_id': session_id
                }, status=404)
                return

            try:
                meta = get_session_meta(filepath)
                thread_name = _extract_thread_name(meta.get('id', session_id))
                if thread_name:
                    meta['thread_name'] = thread_name

                events = parse_events(filepath)

                if not events:
                    self._send_json({
                        'error': 'No messages found in session',
                        'session_id': session_id
                    }, status=404)
                    return

                stats = {
                    'users': sum(1 for e in events if e['role'] == 'user'),
                    'replies': sum(1 for e in events if e['role'] == 'codex_reply'),
                    'thinking': sum(1 for e in events if e['role'] == 'codex_think'),
                    'total': len(events),
                }

                self._send_json({
                    'meta': meta,
                    'events': events,
                    'stats': stats,
                })
                return

            except Exception as e:
                self._send_json({
                    'error': f'Failed to parse session: {str(e)}',
                    'session_id': session_id
                }, status=500)
                return

        # 404
        self._send_json({'error': 'Not found', 'path': path}, status=404)

    def do_HEAD(self):
        """Return lightweight headers for health checks."""
        parsed = urlparse(self.path)
        path = unquote(parsed.path).rstrip('/')

        if path == '' or path == '/index.html':
            body = self._read_index().encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
            self.end_headers()
            return

        self.send_response(404)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', '0')
        self.end_headers()

    def do_OPTIONS(self):
        """Handle CORS preflight."""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, HEAD, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()


# ─── Server Startup ──────────────────────────────────────────────────────────

def find_available_port(start: int = 8080, max_attempts: int = 10) -> int:
    """Find an available port starting from `start`."""
    for port in range(start, start + max_attempts):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(('127.0.0.1', port)) != 0:
                return port
    raise OSError(f"No available ports in range {start}-{start + max_attempts}")


def main():
    parser = argparse.ArgumentParser(
        description='Codex Session Viewer — browse your Codex conversations in a web UI'
    )
    parser.add_argument(
        '-p', '--port', type=int, default=8080,
        help='Port to serve on (default: 8080, auto-increments if occupied)'
    )
    parser.add_argument(
        '--no-open', action='store_true',
        help="Don't automatically open the browser"
    )
    args = parser.parse_args()

    try:
        port = find_available_port(args.port)
    except OSError as e:
        print(f"Error: {e}")
        sys.exit(1)

    server = HTTPServer(('0.0.0.0', port), SessionViewerHandler)
    url = f'http://localhost:{port}'

    print()
    print('  ╔══════════════════════════════════════════╗')
    print('  ║     Codex Session Viewer                 ║')
    print('  ╚══════════════════════════════════════════╝')
    print()
    print(f'  Serving at: {url}')
    print(f'  Press Ctrl+C to stop')
    print()

    if port != args.port:
        print(f'  (Port {args.port} was occupied, using {port} instead)')
        print()

    if not args.no_open:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n  Shutting down...')
        server.server_close()
        print('  Goodbye.')
        sys.exit(0)


if __name__ == '__main__':
    main()
