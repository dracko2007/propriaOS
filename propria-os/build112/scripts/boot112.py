#!/usr/bin/env python3
# boot112.py <nome> <disco1[,disco2]> - sobe um guest e fica
# segurando (o QEMU e os sockets vivem enquanto este processo
# viver). O agente dirige por fora: drv112.py (tela/teclas),
# ssh112.py (leitura de resultados como nas).
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("RAM_TESTE", "4096")
from harness112 import Guest

nome = sys.argv[1]
discos = sys.argv[2].split(",")
g = Guest(discos, nome)
print("guest %s no ar (pid qemu %s)" % (nome, g.qemu.pid), flush=True)
while True:
    time.sleep(60)
