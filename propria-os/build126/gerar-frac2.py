#!/usr/bin/env python3
"""build126: monta as duas pastas servidas dos cenarios fracionados.
fracA: alvo 25.5 (elos 25 disponiveis). fracC: alvo 26 (elos 25 e 25.5).
Nomes no padrao da shell: manifesto-<v>.json + manifesto-<v>.json.sig."""
import json, hashlib, subprocess, shutil
from pathlib import Path

B = Path.home() / 'workspace/propria-os'
V25 = B / 'github-ota/v25'
PRIV = B / 'assinatura/chave-privada.pem'
PUB = B / 'assinatura/chave-publica.pem'
RAIZ = B / 'build126'
FR_A = RAIZ / 'fracA'; FR_C = RAIZ / 'fracC'
for d in (FR_A, FR_C):
    if d.exists(): shutil.rmtree(d)
    d.mkdir(parents=True)

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def assinar(obj, destino):
    destino.write_bytes(json.dumps(obj, indent=2, ensure_ascii=False).encode())
    subprocess.run(['openssl', 'pkeyutl', '-sign', '-inkey', str(PRIV), '-rawin',
                    '-in', str(destino), '-out', str(destino) + '.sig'], check=True)
def verifica(p):
    r = subprocess.run(['openssl', 'pkeyutl', '-verify', '-pubin', '-inkey', str(PUB),
                        '-rawin', '-in', str(p), '-sigfile', str(p) + '.sig'],
                       capture_output=True, text=True)
    assert 'erified' in r.stdout, (p, r.stdout, r.stderr)

m25 = json.loads((V25 / 'manifesto.json').read_text())
h25 = sha(V25 / 'manifesto.json'); h24 = sha(V25 / 'manifesto-24.json')
assert h25 == 'f147e3b1e91f7b12f0c781cb72864aec0c6c2b24ae8450da9115fb6d1524f84a', h25
assert h24 == '1814ec7d5cbbcb40bb3eed3296bd47d02c1fcf2b2c25417168486fd634cb440f', h24

m255 = json.loads(json.dumps(m25)); m255['versao'] = 25.5; m255['anterior'] = h25
m255['componentes']['apps']['versao'] = '9.3.23'
p255 = RAIZ / 'tmp-25.5.json'; assinar(m255, p255); h255 = sha(p255); verifica(p255)

m26 = json.loads(json.dumps(m255)); m26['versao'] = 26; m26['anterior'] = h255
m26['componentes']['apps']['versao'] = '9.3.24'
p26 = RAIZ / 'tmp-26.json'; assinar(m26, p26); verifica(p26)

# fracA: alvo 25.5; elos: 25 (24 nao e elo da caminhada 24->25.5? e: 24->25->25.5, elo=25)
shutil.copyfile(p255, FR_A / 'manifesto.json'); shutil.copyfile(str(p255) + '.sig', FR_A / 'manifesto.json.sig')
shutil.copyfile(V25 / 'manifesto.json', FR_A / 'manifesto-25.json'); shutil.copyfile(V25 / 'manifesto.json.sig', FR_A / 'manifesto-25.json.sig')
# fracC: alvo 26; elos: 25 e 25.5
shutil.copyfile(p26, FR_C / 'manifesto.json'); shutil.copyfile(str(p26) + '.sig', FR_C / 'manifesto.json.sig')
shutil.copyfile(V25 / 'manifesto.json', FR_C / 'manifesto-25.json'); shutil.copyfile(V25 / 'manifesto.json.sig', FR_C / 'manifesto-25.json.sig')
shutil.copyfile(p255, FR_C / 'manifesto-25.5.json'); shutil.copyfile(str(p255) + '.sig', FR_C / 'manifesto-25.5.json.sig')
for d in (FR_A, FR_C):
    for f in sorted(d.glob('*.json')): verifica(f)
    print(d.name, sorted(x.name for x in d.iterdir()))
print('sha25=', h25); print('sha25.5=', h255); print('sha26=', sha(FR_C / 'manifesto.json'))
p255.unlink(); Path(str(p255) + '.sig').unlink(); p26.unlink(); Path(str(p26) + '.sig').unlink()
print('FRAC2-OK')
