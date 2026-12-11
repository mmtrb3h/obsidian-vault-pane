#!/usr/bin/env python3
import json
import os
import plistlib
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

LABEL = 'local.obsidian-vault-pane'
SOURCE = Path(__file__).resolve().parent / 'runtime'


def install(vault):
    if not (vault / '.obsidian').is_dir():
        raise ValueError('Obsidianで開いた保管庫のフォルダを選んでください。')
    home = Path.home()
    support = home / 'Library/Application Support/Obsidian Vault Pane'
    support.mkdir(parents=True, exist_ok=True)
    agent = home / 'Library/LaunchAgents' / (LABEL + '.plist')
    agent.parent.mkdir(parents=True, exist_ok=True)
    previous = plistlib.loads(agent.read_bytes()) if agent.exists() else None
    domain = 'gui/' + str(os.getuid())
    service = domain + '/' + LABEL
    if previous:
        port = int(previous['ProgramArguments'][-1])
        token = previous['EnvironmentVariables']['OBSIDIAN_VAULT_PANE_TOKEN']
    else:
        with socket.socket() as listener:
            try:
                listener.bind(('127.0.0.1', 51886))
            except OSError:
                listener.bind(('127.0.0.1', 0))
            port = listener.getsockname()[1]
        token = secrets.token_urlsafe(32)

    runtime = support / 'runtime'
    with tempfile.TemporaryDirectory(dir=support) as stage:
        staged = Path(stage) / 'runtime'
        shutil.copytree(SOURCE, staged)
        if previous and subprocess.run(['launchctl', 'print', service], stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL).returncode == 0:
            subprocess.run(['launchctl', 'bootout', service], check=True)
        if runtime.exists():
            runtime.rename(Path(stage) / 'previous')
        staged.rename(runtime)

    config = {
        'Label': LABEL, 'RunAtLoad': True, 'KeepAlive': True,
        'ProgramArguments': [sys.executable, str(runtime / 'vault.py'), str(vault), '--port', str(port)],
        'EnvironmentVariables': {'OBSIDIAN_VAULT_PANE_TOKEN': token},
        'StandardErrorPath': str(support / 'server.log'),
    }
    with tempfile.NamedTemporaryFile(dir=agent.parent, delete=False) as file:
        plistlib.dump(config, file)
    os.replace(file.name, agent)
    subprocess.run(['launchctl', 'bootstrap', domain, str(agent)], check=True)
    prefix = f'http://127.0.0.1:{port}/{token}/'
    for _ in range(40):
        try:
            with urlopen(prefix + 'list', timeout=2) as response:
                if json.load(response)['vault'] == vault.name:
                    return prefix + 'vault'
        except URLError:
            pass
        time.sleep(0.25)
    raise RuntimeError('保管庫を開けませんでした。ログを確認してください。 ' + str(support / 'server.log'))


if __name__ == '__main__':
    result = subprocess.run(['osascript', '-e', 'POSIX path of (choose folder with prompt "このMacで開きたいObsidianの保管庫フォルダを選んでください")'],
                            capture_output=True, text=True)
    if result.returncode:
        sys.exit(0 if '-128' in result.stderr else result.stderr)
    url = install(Path(result.stdout.rstrip('\n')).resolve())
    subprocess.run(['pbcopy'], input=url, text=True, check=True)
    print('保管庫のURLをコピーしました。Codexで ⌘⇧B を押し、右ペインに貼り付けてください。\n' + url)
