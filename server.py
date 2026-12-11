"""Serve one Obsidian drawing to a local browser, preserving the surrounding Markdown."""
from threading import Lock
import hashlib
import json
import mimetypes
import os
from pathlib import Path
import re
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
BLOCK = re.compile(rb'(?m)^```json !!!_START_OF_TLDRAW_DATA__DO_NOT_CHANGE_THIS_PHRASE_!!![^\S\r\n]*\r?\n(?P<body>[\s\S]*?)\r?\n!!!_END_OF_TLDRAW_DATA__DO_NOT_CHANGE_THIS_PHRASE_!!!\r?\n```')
save_lock = Lock()
MAX_BYTES = 96 * 1024 * 1024


def read_note(note):
    data = note.read_bytes()
    matches = list(BLOCK.finditer(data))
    if len(matches) != 1:
        raise ValueError("tldraw のデータ領域を一つに特定できません")
    block = matches[0]
    doc = json.loads(block['body'])
    if doc['raw']['tldrawFileFormatVersion'] != 1 or not isinstance(doc['raw']['records'], list):
        raise ValueError("未対応の図面形式です")
    return data, block, doc


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace_unchanged(note, data, result):
    with tempfile.NamedTemporaryFile(dir=note.parent, prefix='.tldraw-', delete=False) as tmp:
        tmp_path = Path(tmp.name)
        try:
            tmp.write(result)
            tmp.flush()
            os.fchmod(tmp.fileno(), note.stat().st_mode & 0o777)
            os.fsync(tmp.fileno())
            if note.read_bytes() != data:
                raise FileChanged
            os.replace(tmp_path, note)
        finally:
            tmp_path.unlink(missing_ok=True)


class FileChanged(Exception):
    pass


class Pane(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, body, mime='application/json', **headers):
        self.send_response(status)
        self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; media-src 'self' data: blob:; connect-src 'self' data: blob:; frame-src 'none'; frame-ancestors 'none'; worker-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'none'")
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    @property
    def address(self):
        host, port = self.server.server_address
        return f"{host}:{port}"

    def do_GET(self):
        path = self.route()
        if path == 'note':
            try:
                note = self.note_path()
                data, _, doc = read_note(note)
                self.send(200, json.dumps({'name': note.name, 'raw': doc['raw'], 'revision': digest(data)}).encode())
            except (OSError, ValueError, KeyError) as error:
                self.send(422, str(error).encode(), 'text/plain;charset=utf-8')
            return
        if path in ('', 'app.js', 'app.css'):
            static = ROOT / 'dist' / (path or 'index.html')
        elif path and path.startswith('assets/'):
            assets = ROOT / 'node_modules/@tldraw/assets'
            static = (assets / path[7:]).resolve()
            if assets not in static.parents:
                return self.send(404, b'')
        else:
            return self.send(404, b'')
        if not static.is_file():
            return self.send(404, b'')
        self.send(200, static.read_bytes(), mimetypes.guess_type(static.name)[0] or 'application/octet-stream')

    def do_POST(self):
        if self.route() != 'note' or self.headers.get('Origin') != 'http://' + self.address or self.headers.get_content_type() != 'application/json':
            return self.send(403, b'')
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= MAX_BYTES:
                return self.send(413, b'')
            changes = json.loads(self.rfile.read(length))
            with save_lock:
                note = self.note_path()
                data, block, doc = read_note(note)
                if self.headers.get('If-Match') != digest(data):
                    return self.send(409, b'')
                records = {r['id']: r for r in doc['raw']['records']}
                for key in changes['remove']:
                    records.pop(key, None)
                for record in changes['put']:
                    records[record['id']] = record
                doc['raw']['records'] = list(records.values())
                body = json.dumps(doc, ensure_ascii=False, indent='\t', allow_nan=False).encode()
                if b'\r\n' in block['body']:
                    body = body.replace(b'\n', b'\r\n')
                result = data[:block.start('body')] + body + data[block.end('body'):]
                replace_unchanged(note, data, result)
                self.send(200, json.dumps({'revision': digest(result)}).encode())
        except FileChanged:
            self.send(409, b'')
        except (OSError, ValueError, TypeError, KeyError) as error:
            self.send(422, str(error).encode(), 'text/plain;charset=utf-8')
