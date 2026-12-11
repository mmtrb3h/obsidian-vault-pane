"""Build the runtime and package the Finder installer."""
import argparse
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

cli = argparse.ArgumentParser(description=__doc__)
cli.add_argument('--drawings', action='store_true', help='Build the optional tldraw edition for local use')
args = cli.parse_args()
subprocess.run(['npm', 'run', 'build:drawings' if args.drawings else 'build'], check=True)
prefix = Path('Obsidian Vault Pane')
runtime = prefix / 'runtime'
archive = 'Obsidian-Vault-Pane-Drawings.zip' if args.drawings else 'Obsidian-Vault-Pane-Mac.zip'
with ZipFile(archive, 'w', ZIP_DEFLATED) as out:
    for name in ['セットアップ.command', 'README.md']:
        out.write(name, str(prefix / name))
    for name in ['vault.py', 'server.py', 'dist/app.js', 'dist/app.css', 'dist/index.html']:
        out.write(name, str(runtime / name))
    out.write('docs/vault.png', str(prefix / 'docs/vault.png'))
    for package in ['react', 'react-dom', 'scheduler']:
        p = Path('node_modules', package, 'LICENSE')
        out.write(p, str(prefix / 'licenses' / (package + '.txt')))
    if args.drawings:
        out.write('docs/tldraw-LICENSE.md', str(prefix / 'licenses/tldraw.md'))
        for path in sorted(Path('node_modules/@tldraw/assets').rglob('*')):
            if path.is_file():
                out.write(path, str(runtime / path))
print(archive)
