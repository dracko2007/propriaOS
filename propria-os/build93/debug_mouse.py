#!/usr/bin/env python3
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, BASE, ppm2png

g = Guest([os.path.join(BASE, "teste-a.img"),
           os.path.join(BASE, "teste-b.img")], "mouse")
try:
    print("boot:", g.esperar("propria> ", 600), flush=True)
    g.enviar("sair")
    print("root:", g.esperar("MODO TESTE", 60), flush=True)
    time.sleep(20)
    g.enviar("apk add --quiet xdotool 2>&1 | tail -1; echo XDOPRONTO")
    print("xdo:", g.esperar("XDOPRONTO", 240), flush=True)
    d0 = len(g.texto())
    g.enviar("DISPLAY=:0 xdotool getdisplaygeometry; "
             "DISPLAY=:0 xdotool mousemove 60 303; "
             "DISPLAY=:0 xdotool getmouselocation; echo FIMLOC")
    g.esperar("\nFIMLOC", 60, d0)
    print("LOC1:", g.texto()[d0:], flush=True)
    g.enviar("DISPLAY=:0 sh -c 'cd /opt/propria && nohup "
             "./propria-c apps/instalador.propria "
             ">/tmp/gui.log 2>&1 &'; echo GUILANCADO")
    g.esperar("GUILANCADO", 30)
    time.sleep(6)
    d0 = len(g.texto())
    g.enviar("DISPLAY=:0 xdotool search --name 'Instalar' "
             "getwindowgeometry; echo FIMGEO")
    g.esperar("\nFIMGEO", 60, d0)
    print("GEO:", g.texto()[d0:], flush=True)
    d0 = len(g.texto())
    g.enviar("DISPLAY=:0 xdotool mousemove 60 303 click 1; "
             "DISPLAY=:0 xdotool getmouselocation; echo FIMCLK")
    g.esperar("\nFIMCLK", 60, d0)
    print("CLK:", g.texto()[d0:], flush=True)
    time.sleep(3)
    g.screendump(os.path.join(BASE, "mouse-teste.ppm"))
    ppm2png(os.path.join(BASE, "mouse-teste.ppm"),
            os.path.join(BASE, "mouse-teste.png"))
    print("dump ok", flush=True)
finally:
    g.desligar()
