#!/usr/bin/env python3
"""build126: fixture 28 v2 - igual a v1, mas o componente apps
sobe para 9.3.23 (mesmo tarball, outro rotulo): o verificar so
oferece quando algum componente muda de versao."""
import json, hashlib, subprocess, shutil
from pathlib import Path

B = Path.home() / 'workspace/propria-os'
FIX27 = B / 'build126/fixture-repo'
DEST = B / 'build126/fixture28-repo'
PRIV = B / 'assinatura/chave-privada.pem'
PUB = B / 'assinatura/chave-publica.pem'

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

h27 = sha(FIX27 / 'manifesto.json')
m = json.loads((FIX27 / 'manifesto.json').read_text())
m['versao'] = 28
m['anterior'] = h27
m['componentes']['apps']['versao'] = '9.3.23'
m['componentes']['apps']['arquivo'] = 'apps-9.3.23.tar.gz'
if DEST.exists(): shutil.rmtree(DEST)
DEST.mkdir(parents=True)
for f in FIX27.iterdir():
    if f.name.startswith(('manifesto', 'motor-', 'apps-', 'servicos-', 'desktop-', 'shell-')):
        shutil.copyfile(f, DEST / f.name)
shutil.copyfile(FIX27 / 'apps-9.3.22.tar.gz', DEST / 'apps-9.3.23.tar.gz')
(DEST / 'manifesto.json').write_bytes(json.dumps(m, indent=2, ensure_ascii=False).encode())
subprocess.run(['openssl', 'pkeyutl', '-sign', '-inkey', str(PRIV), '-rawin',
                '-in', str(DEST / 'manifesto.json'), '-out', str(DEST / 'manifesto.json.sig')], check=True)
r = subprocess.run(['openssl', 'pkeyutl', '-verify', '-pubin', '-inkey', str(PUB),
                    '-rawin', '-in', str(DEST / 'manifesto.json'),
                    '-sigfile', str(DEST / 'manifesto.json.sig')], capture_output=True, text=True)
assert 'erified' in r.stdout, r.stdout + r.stderr
print('fixture28b manifesto sha:', sha(DEST / 'manifesto.json'))
print('apps:', m['componentes']['apps'])
print('FIXTURE28B-OK')
