#!/usr/bin/env python3
# Prova (c) da frente C: extrai o laco de espera REAL do
# 00-dados.start entregue e o executa com um blkid simulado:
#   caso A: o dispositivo aparece no 1o passo -> sai com PASSOS=1
#           em ~0,2 s (o sleep 1 antigo pagaria ~1 s);
#   caso B: o dispositivo nunca aparece -> PASSOS=75, teto de
#           15 s mantido (75 x 0,2 s).
import os
import re
import subprocess
import sys
import tempfile
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
STARTER = os.path.join(AQUI, "..", "..", "comp-servicos", "etc",
                       "local.d", "00-dados.start")

txt = open(STARTER).read()
m = re.search(r"(?ms)^PASSOS=0\nwhile .*?^done\n", txt)
if not m:
    print("FALHA: laco PASSOS nao encontrado no 00-dados.start")
    sys.exit(1)
laco = m.group(0)
print("laco extraido do 00-dados.start entregue:")
print(laco)

MODELO = """#!/bin/sh
CONT=%s
LIMIAR=%d
blkid() {
  n=$(cat "$CONT"); n=$((n + 1)); echo $n > "$CONT"
  if [ "$n" -ge "$LIMIAR" ]; then
    echo '/dev/sda7: LABEL="PROPRIA_DADOS" TYPE="ext4"'
  fi
}
CANDS=""
%s
echo "PASSOS=$PASSOS CANDS=$CANDS"
"""


def caso(nome, limiar):
    tmp = tempfile.mkdtemp(prefix="prova-espera-")
    cont = os.path.join(tmp, "cont")
    with open(cont, "w") as f:
        f.write("0")
    script = os.path.join(tmp, "caso.sh")
    with open(script, "w") as f:
        f.write(MODELO % (cont, limiar, laco))
    t0 = time.time()
    r = subprocess.run(["sh", script], capture_output=True,
                       text=True, timeout=60)
    dur = time.time() - t0
    print("%s: saida=%r duracao=%.2fs" % (nome, r.stdout.strip(), dur))
    return r.stdout, dur


falhas = []
sa, da = caso("caso A (aparece no 1o passo)", 1)
if "PASSOS=1 " not in sa:
    falhas.append("caso A nao saiu com PASSOS=1")
if not (0.15 <= da < 1.0):
    falhas.append("caso A duracao fora do esperado (~0,2 s): %.2f" % da)
sb, db = caso("caso B (nunca aparece)", 999999)
if "PASSOS=75 " not in sb:
    falhas.append("caso B nao parou com PASSOS=75")
if not (14.0 <= db <= 17.0):
    falhas.append("caso B duracao fora do teto de 15 s: %.2f" % db)

if falhas:
    for f in falhas:
        print("FALHA: " + f)
    sys.exit(1)
print("PROVA (c) PASSOU")
