#!/usr/bin/env python3
# drv114.py <nome> <comando...> - alimenta a fila do guest114 e
# espera a confirmacao na saida (ultima linha muda).
import os
import sys
import time

BASE = "/home/hatch/workspace/propria-os/build116/aceite"
nome = sys.argv[1]
comando = " ".join(sys.argv[2:])
FILA = os.path.join(BASE, "fila-%s.txt" % nome)
SAIDA = os.path.join(BASE, "saida-%s.log" % nome)


def n_linhas():
    try:
        with open(SAIDA) as f:
            return len(f.read().splitlines())
    except OSError:
        return 0


antes = n_linhas()
with open(FILA, "a") as f:
    f.write(comando + "\n")
# comandos longos (type/typefile/install) demoram; espera
# proporcional ou ate aparecer linha nova apos a execucao
limite = 900
if comando.startswith("typefile"):
    limite = 1800
ini = time.time()
ultimo = antes
estavel = 0
while time.time() - ini < limite:
    time.sleep(2)
    n = n_linhas()
    if n > ultimo:
        ultimo = n
        estavel = 0
    else:
        estavel += 1
    # a linha de confirmacao da execucao contem o eco do comando
    try:
        with open(SAIDA) as f:
            linhas = f.read().splitlines()
    except OSError:
        linhas = []
    novos = linhas[antes:]
    chave = {"dump": "dump feito", "click": "click ",
             "type": "digitado", "typefile": "digitado",
             "key": "tecla:", "serial": "serial>>",
             "serialwait": "serialwait", "sleep": "sleep ",
             "poweroff": "poweroff"}.get(comando.split(" ")[0],
                                         "")
    if chave and any(chave in l for l in novos):
        break
    if comando.startswith("sleep") and estavel >= 3 and \
            time.time() - ini > float(comando.split()[1]) + 10:
        break
with open(SAIDA) as f:
    todas = f.read().splitlines()
for l in todas[antes:]:
    print(l)
