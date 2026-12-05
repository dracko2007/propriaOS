#!/usr/bin/env python3
# Sobe o guest "drv" (live912 + S, SeaBIOS/kernel direto),
# responde ao assistente de primeira inicializacao e fica
# vivo para o drv113.py dirigir (desktop/xterm).
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("RAM_TESTE", "4096")
from harness113sb import Guest

BASE = "/home/hatch/workspace/propria-os/build113"
SENHA = "senhaTeste113"
g = Guest([os.path.join(BASE, "live912.img"),
           os.path.join(BASE, "disco-s.img")], "drv")
try:
    if g.esperar("primeira inicializacao", 1500):
        time.sleep(3)
        g.enviar(SENHA)
        time.sleep(5)
        g.enviar(SENHA)
        print("wizard respondido", flush=True)
    print("shell:", g.esperar("propria> ", 1500), flush=True)
    with open(os.path.join(BASE, "logs", "drv-pronto.txt"), "w") as f:
        f.write("pronto\n")
    while True:
        time.sleep(60)
finally:
    g.desligar()
