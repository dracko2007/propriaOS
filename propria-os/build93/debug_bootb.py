#!/usr/bin/env python3
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, BASE, ppm2png

g = Guest([os.path.join(BASE, "teste-b.img")], "boot")
try:
    ini = time.time()
    ultimo = 0
    while time.time() - ini < 300:
        t = g.texto()
        if len(t) > ultimo:
            print(t[ultimo:], end="", flush=True)
            ultimo = len(t)
        if "propria> " in t:
            print("\n=== PROMPT OK", flush=True)
            break
        time.sleep(3)
    g.screendump(os.path.join(BASE, "boot-b.ppm"))
    ppm2png(os.path.join(BASE, "boot-b.ppm"),
            os.path.join(BASE, "boot-b.png"))
    with open(os.path.join(BASE, "logs-bootb.txt"), "w") as f:
        f.write(g.texto())
    print("\n=== dump feito", flush=True)
finally:
    g.desligar()
