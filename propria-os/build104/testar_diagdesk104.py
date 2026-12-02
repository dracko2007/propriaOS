# Diagnostico do desktop 9.1.2 a 1080p: a sessao sobe? Espera longa
# apos o X, lista processos graficos e despeja a tela 2x.
import functools
import hashlib
import http.server
import os
import socket
import subprocess
import sys
import threading
import time

sys.path.insert(0, "/home/hatch/workspace/propria-os/build104")
from testar_instalador93 import nota, resultados, ppm2png

BASE = "/home/hatch/workspace/propria-os/build104"
IMG = os.path.join(BASE, "boot912t.img")
sys.argv = [sys.argv[0], IMG]  # testar_desktop104 le BOOT de argv[1]
from testar_desktop104 import GuestDesk

_handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                             directory=BASE)
_httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8898), _handler)
threading.Thread(target=_httpd.serve_forever, daemon=True).start()


def dump(g, nome):
    p = os.path.join(BASE, nome + ".ppm")
    g.screendump(p)
    ppm2png(p, os.path.join(BASE, nome + ".png"))
    with open(p, "rb") as f:
        data = f.read()
    print("dump %s: %d bytes, md5 %s" % (
        nome, len(data), hashlib.md5(data).hexdigest()[:10]), flush=True)


def main():
    g = GuestDesk([IMG], "dg")
    try:
        d0 = len(g.texto())
        nota("boot live (propria>)", g.esperar("propria> ", 1800, d0))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 300))
        ok = False
        for _ in range(72):
            d0 = len(g.texto())
            g.enviar("test -S /tmp/.X11-unix/X0 && echo XSIM || echo XNAO; "
                     "echo XFIM")
            if g.esperar("\nXFIM", 30, d0) and "XSIM" in g.texto()[d0:]:
                ok = True
                break
            time.sleep(5)
        nota("servidor X no ar", ok)
        print("esperando 240s para a sessao pintar...", flush=True)
        time.sleep(240)
        d0 = len(g.texto())
        g.enviar("ps aux | grep -E 'Xorg|icewm|propria-c|pcmanfm' | "
                 "grep -v grep; echo PSFIM")
        g.esperar("\nPSFIM", 60, d0)
        print("PS:", g.texto()[d0:][-1500:], flush=True)
        d0 = len(g.texto())
        g.enviar("ls /root/.xsession-errors /tmp/*.log 2>/dev/null; "
                 "tail -5 /root/.xsession-errors 2>/dev/null; echo LOGFIM")
        g.esperar("\nLOGFIM", 60, d0)
        print("LOGS:", g.texto()[d0:][-1200:], flush=True)
        g.enviar("chvt 7; echo CHVTOK")
        g.esperar("CHVTOK", 30)
        time.sleep(5)
        dump(g, "diag-desk-1")
        time.sleep(60)
        dump(g, "diag-desk-2")
    finally:
        g.desligar()
        with open(os.path.join(BASE, "logs-diagdesk.txt"), "w") as f:
            f.write(g.texto())
    resultados("DIAGDESK")


if __name__ == "__main__":
    main()
