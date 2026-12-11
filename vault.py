"""Loopback-only browser for one local vault."""
import argparse
import json
import os
from pathlib import Path
import re
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from server import Pane, ThreadingHTTPServer, FileChanged, MAX_BYTES, ROOT, digest, replace_unchanged, save_lock


class Vault(Pane):
    def route(self):
        path = urlsplit(self.path).path
        if self.headers.get('Host') == self.address and path.startswith(self.server.prefix):
            return path[len(self.server.prefix):]
        return None

    def target(self):
        relative = parse_qs(urlsplit(self.path).query).get('path', [''])[0]
        folder = self.server.vault
        for part in relative.split('/') if relative else ():
            if not part or part.startswith('.') or any(c in part for c in '\\:\0\r\n'):
                raise ValueError('このパスは開けません')
            folder = folder / part
            if folder.is_symlink():
                raise ValueError('このリンクは開けません')
        return folder

    def note_path(self):
        p = self.target()
        if p.suffix.lower() != '.md' or not p.is_file():
            raise ValueError('Markdownファイルを選んでください')
        return p

    def result(self, obj, status=200):
        self.send(status, json.dumps(obj, ensure_ascii=False).encode())

    def do_GET(self):
        op = self.route()
        try:
            if op == 'vault':
                return self.send(200, (ROOT/'dist/index.html').read_bytes(), 'text/html;charset=utf-8')
            if op == 'list':
                directory = self.target()
                items = []
                for p in directory.iterdir():
                    if p.name.startswith('.') or p.is_symlink():
                        continue
                    items.append({'name': p.name, 'folder': p.is_dir()})
                return self.result({'vault': self.server.vault.name, 'items': items})
            if op == 'document':
                p = self.note_path()
                data = p.read_bytes()
                if b'```json !!!_START_OF_TLDRAW_DATA' in data:
                    return self.result({'drawing': True, 'path': str(p)})
                return self.result({'text': data.decode('utf-8'), 'revision': digest(data)})
            if op == 'download':
                p = self.target()
                return self.send(200, p.read_bytes(), 'application/octet-stream', **{'Content-Disposition':'attachment'})
            return super().do_GET()
        except (OSError, ValueError) as error:
            self.send(422, str(error).encode(), 'text/plain;charset=utf-8')

    def do_POST(self):
        op = self.route()
        if op == 'note':
            return super().do_POST()
        if op not in ('create','upload','save') or self.headers.get('Origin') != 'http://' + self.address:
            return self.send(403, b'')
        try:
            size = int(self.headers.get('Content-Length', '-1'))
            if not 0 <= size <= MAX_BYTES:
                return self.send(413, b'')
            payload = self.rfile.read(size)
            with save_lock:
                if op == 'save':
                    path = self.note_path()
                    data = path.read_bytes()
                    if self.headers.get('If-Match') != digest(data):
                        raise FileChanged()
                    if b'```json !!!_START_OF_TLDRAW_DATA' in data:
                        raise ValueError('図面はキャンバスで編集してください')
                    payload.decode('utf-8')
                    replace_unchanged(path, data, payload)
                    return self.result({'revision': digest(payload)})
                if op == 'upload':
                    path = self.target()
                    if path == self.server.vault:
                        raise ValueError('ファイル名を指定してください')
                else:
                    item = json.loads(payload)
                    name = item['name'].strip()
                    if not name or name.startswith('.') or any(c in name for c in '/\\:\0\n\r'):
                        raise ValueError('名前を確認してください')
                    kind = item['kind']
                    directory = self.target()
                    if kind == 'folder':
                        (directory/name).mkdir()
                        return self.result({'name': name}, 201)
                    if kind not in ('drawing','markdown'):
                        raise ValueError('未対応の種類です')
                    path = directory / (name if name.lower().endswith('.md') else name+'.md')
                    payload = b''
                    if kind == 'drawing':
                        raw = item['raw']
                        doc = {'meta': {'uuid': str(uuid4()), 'plugin-version': '1.35.1', 'tldraw-version':'5.6.0'}, 'raw': raw}
                        body = json.dumps(doc, ensure_ascii=False, indent='\t')
                        payload = ('---\ntldraw-file: true\ntags:\n  - tldraw\n---\n\n```json !!!_START_OF_TLDRAW_DATA__DO_NOT_CHANGE_THIS_PHRASE_!!!\n'+body+'\n!!!_END_OF_TLDRAW_DATA__DO_NOT_CHANGE_THIS_PHRASE_!!!\n```\n').encode()
                with path.open('xb') as out:
                    out.write(payload)
                self.result({'name': path.name}, 201)
        except FileExistsError:
            self.send(409, '同じ名前がすでにあります'.encode(), 'text/plain;charset=utf-8')
        except FileChanged:
            self.send(409, 'ほかで更新されました。編集内容をコピーしてから再読み込みしてください'.encode(), 'text/plain;charset=utf-8')
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.send(422, str(error).encode(), 'text/plain;charset=utf-8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('vault', type=Path)
    cli.add_argument('--port', default=51886, type=int)
    args = cli.parse_args()
    token = os.environ['OBSIDIAN_VAULT_PANE_TOKEN']
    if not re.fullmatch(r'[a-zA-Z0-9_-]{32,}', token):
        cli.error('Invalid vault token')
    with ThreadingHTTPServer(('127.0.0.1', args.port), Vault) as server:
        server.vault = args.vault.resolve(strict=True)
        server.prefix = '/' + token + '/'
        server.serve_forever()
