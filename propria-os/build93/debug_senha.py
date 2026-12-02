#!/usr/bin/env python3
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, BASE, SENHA

g = Guest([os.path.join(BASE, "teste-b.img")], "r6")
try:
    print("boot:", g.esperar("propria> ", 600), flush=True)
    g.enviar("sair")
    print("root:", g.esperar("MODO TESTE", 60), flush=True)
    time.sleep(45)
    d0 = len(g.texto())
    g.enviar("grep '^nas:' /etc/shadow | cut -c1-40; "
             "cut -d: -f2 /opt/propria/dados/.config/usuarios.shadow "
             "| cut -c1-30; echo FIMHASH")
    g.esperar("\nFIMHASH", 60, d0)
    print(g.texto()[d0:], flush=True)
    d0 = len(g.texto())
    g.enviar("curl -s -X POST --data 'username=admin&password=" +
             SENHA + "' http://127.0.0.1:8080/api/v2/auth/login; "
             "echo; echo FIMQBIT")
    g.esperar("\nFIMQBIT", 60, d0)
    print("QBIT:", g.texto()[d0:], flush=True)
    d0 = len(g.texto())
    g.enviar("smbclient //127.0.0.1/dados -U nas%senhaERRADA "
             "-c 'ls' 2>&1 | head -3; echo FIMSMBERR")
    g.esperar("\nFIMSMBERR", 90, d0)
    print("SMB-ERRADA:", g.texto()[d0:], flush=True)
    with open(os.path.join(BASE, "logs-r6.txt"), "w") as f:
        f.write(g.texto())
finally:
    g.desligar()
