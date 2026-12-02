#!/usr/bin/env python3
# Depuracao interativa build106: boot + diagnostico da sessao.
# Deixa o QEMU VIVO ao sair (os sockets ser/mon ficam livres
# para a proxima fase conectar).
import functools
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, "/home/hatch/workspace/propria-os/build104")
sys.path.insert(0, "/home/hatch/workspace/propria-os/build106")
sys.argv = [sys.argv[0], "/dev/null"]
from testar_instalador93 import ppm2png
from testar_desktop104 import GuestDesk

BASE = "/home/hatch/workspace/propria-os/build106"
BOOT = os.path.join(BASE, "boot106.img")


def serial(g, cmd, marca, timeout=120):
    d0 = len(g.texto())
    g.enviar(cmd + "; echo " + marca)
    g.esperar(marca, timeout, d0)
    seg = g.texto()[d0:]
    print("### %s\n%s" % (cmd, seg[-1500:]), flush=True)
    return seg


def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8898),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = GuestDesk([BOOT], "dbg")
    print("boot:", g.esperar("propria> ", 1500), flush=True)
    g.enviar("sair")
    print("teste:", g.esperar("MODO TESTE", 300), flush=True)
    time.sleep(2)
    serial(g, "ps w | grep -E 'Xorg|icewm|desktop|propria-c' | "
              "grep -v grep", "PS1", 60)
    serial(g, "ls /tmp/.X11-unix/ 2>/dev/null; "
              "ls -la /tmp/*.log 2>/dev/null | head; "
              "cat /etc/propria/xinitrc", "XI1", 60)
    serial(g, "tail -30 /tmp/desktop.log 2>/dev/null; "
              "tail -30 /tmp/sessao.log 2>/dev/null; "
              "ls /opt/propria/dados/.sistema/", "LOG1", 60)
    g.enviar("chvt 7; echo CHVTOK")
    g.esperar("CHVTOK", 30)
    time.sleep(10)
    ppm = os.path.join(BASE, "logs", "dbg-1.ppm")
    g.screendump(ppm)
    ppm2png(ppm, os.path.join(BASE, "logs", "dbg-1.png"))
    print("DUMP dbg-1", flush=True)
    with open(os.path.join(BASE, "logs", "dbg-transcript.txt"),
              "w") as f:
        f.write(g.texto())
    print("QEMU FICA VIVO pid", g.qemu.pid, flush=True)
    # nao chama desligar: o processo sai e o QEMU fica orfao/vivo
    os._exit(0)


if __name__ == "__main__":
    main()
