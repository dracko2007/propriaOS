#!/usr/bin/env python3
# build106 - diagnostico do pop-up de atualizacao.
# Boot 4096, espera a sessao grafica, e interroga com saidas
# CURTAS e direcionadas (contagens, tails pequenos, marcadores).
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
from testar_desktop104 import GuestDesk, esperar_x

BASE = "/home/hatch/workspace/propria-os/build106"
BOOT = os.path.join(BASE, "boot106.img")


def serial(g, cmd, marca, timeout=120):
    d0 = len(g.texto())
    g.enviar(cmd + "; echo " + marca)
    g.esperar(marca, timeout, d0)
    seg = g.texto()[d0:]
    # imprime so as ultimas 12 linhas do segmento (janela pequena)
    linhas = [l for l in seg.splitlines() if l.strip()]
    print("### %s -> %s" % (marca, " | ".join(linhas[-12:])[:1200]),
          flush=True)
    return seg


def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8898),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = GuestDesk([BOOT], "diag")
    try:
        print("boot:", g.esperar("propria> ", 1500), flush=True)
        g.enviar("sair")
        print("teste:", g.esperar("MODO TESTE", 300), flush=True)
        time.sleep(2)
        serial(g, "wget -q -O /tmp/janelas.py "
               "http://10.0.2.2:8898/janelas.py; "
               "ls /tmp/janelas.py", "HELPOK", 180)
        print("X:", esperar_x(g), flush=True)
        g.enviar("chvt 7; echo CHVTOK")
        g.esperar("CHVTOK", 30)
        # espera a verificacao de boot gravar o estado
        ini = time.time()
        while time.time() - ini < 600:
            seg = serial(g, "cat /opt/propria/dados/.sistema/"
                         "atualizacao-disponivel.txt", "EST1", 60)
            if "versao=11" in seg:
                break
            time.sleep(20)
        # da tempo de a sessao processar varios ciclos de 15 ticks
        time.sleep(90)
        serial(g, "grep -c 'encerrado' /var/log/desktop.log; "
               "wc -l < /var/log/desktop.log", "RESTARTS", 60)
        serial(g, "tail -6 /var/log/desktop.log", "DLOG", 60)
        serial(g, "ps w | grep -c '[d]esktop_sessao'", "PROC", 60)
        serial(g, "DISPLAY=:0 python3 /tmp/janelas.py", "JAN1", 60)
        time.sleep(30)
        serial(g, "DISPLAY=:0 python3 /tmp/janelas.py", "JAN2", 60)
        ppm = os.path.join(BASE, "logs", "diag-popup.ppm")
        g.screendump(ppm)
        ppm2png(ppm, os.path.join(BASE, "logs", "diag-popup.png"))
        print("DUMP diag-popup", flush=True)
    finally:
        g.desligar()
        httpd.shutdown()


if __name__ == "__main__":
    main()
