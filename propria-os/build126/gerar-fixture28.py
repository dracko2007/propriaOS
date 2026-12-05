#!/usr/bin/env python3
"""build126: fixture 28 = conteudo da fixture 27 com versao 28,
anterior = sha do manifesto 27 da fixture. Para a prova da
Frente 2 (janela de progresso real no fluxo do pop-up)."""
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
if DEST.exists(): shutil.rmtree(DEST)
DEST.mkdir(parents=True)
for f in FIX27.iterdir():
    if f.name.startswith(('manifesto', 'motor-', 'apps-', 'servicos-', 'desktop-', 'shell-')):
        shutil.copyfile(f, DEST / f.name)
(DEST / 'manifesto.json').write_bytes(json.dumps(m, indent=2, ensure_ascii=False).encode())
subprocess.run(['openssl', 'pkeyutl', '-sign', '-inkey', str(PRIV), '-rawin',
                '-in', str(DEST / 'manifesto.json'), '-out', str(DEST / 'manifesto.json.sig')], check=True)
r = subprocess.run(['openssl', 'pkeyutl', '-verify', '-pubin', '-inkey', str(PUB),
                    '-rawin', '-in', str(DEST / 'manifesto.json'),
                    '-sigfile', str(DEST / 'manifesto.json.sig')], capture_output=True, text=True)
assert 'erified' in r.stdout, r.stdout + r.stderr
print('fixture28 manifesto sha:', sha(DEST / 'manifesto.json'))
print('anterior (fixture27):', h27)
print('FIXTURE28-OK')
