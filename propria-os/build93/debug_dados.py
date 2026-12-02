#!/usr/bin/env python3
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, BASE

g = Guest([os.path.join(BASE, "teste-a.img"),
           os.path.join(BASE, "teste-b.img")], "dbg2")
try:
    print("boot:", g.esperar("propria> ", 600), flush=True)
    g.enviar("sair")
    print("root:", g.esperar("MODO TESTE", 60), flush=True)
    time.sleep(2)
    d0 = len(g.texto())
    g.enviar("mount | grep -E 'dados|loop'; "
             "for f in /sys/class/block/loop*/loop/backing_file; "
             "do echo $f: $(cat $f); done; "
             "blkid | grep PROPRIA_DADOS; echo FIMDBG")
    g.esperar("\nFIMDBG", 60, d0)
    print(g.texto()[d0:], flush=True)
finally:
    g.desligar()
