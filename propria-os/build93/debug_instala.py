#!/usr/bin/env python3
# Debug da Fase 1: instalar.py em FOREGROUND no serial (sem redirect)
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, BASE, SENHA

g = Guest([os.path.join(BASE, "teste-a.img"),
           os.path.join(BASE, "teste-b.img")], "dbg")
try:
    print("boot:", g.esperar("propria> ", 600), flush=True)
    g.enviar("sair")
    print("root:", g.esperar("MODO TESTE", 60), flush=True)
    time.sleep(2)
    g.enviar("printf 'disco=sdb\\nmodo=livre\\n"
             "confirmar_destruicao=INSTALAR\\nconfirmacao=sdb\\n"
             "arquivo_senha=/tmp/senha93.txt\\n"
             "status=/tmp/instalador-status.txt\\n' "
             "> /tmp/plano93.ini; "
             "printf '" + SENHA + "\\n' > /tmp/senha93.txt; "
             "chmod 600 /tmp/senha93.txt; echo PLANO-OK")
    print("plano:", g.esperar("PLANO-OK", 30), flush=True)
    marca = len(g.texto())
    g.enviar("python3 /opt/propria/sistema/instalador/instalar.py "
             "/tmp/plano93.ini; echo INSTALOU=$?")
    ini = time.time()
    ultimo = 0
    while time.time() - ini < 3000:
        t = g.texto()
        if len(t) > ultimo:
            print(t[ultimo:], end="", flush=True)
            ultimo = len(t)
        if "INSTALOU=" in t[marca:]:
            break
        time.sleep(3)
    print("\n=== fim; aguardando prompt", flush=True)
    with open(os.path.join(BASE, "logs-debug.txt"), "w") as f:
        f.write(g.texto())
finally:
    g.desligar()
