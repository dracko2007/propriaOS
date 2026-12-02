#!/usr/bin/env python3
# Prova grafica focada (v2): navega a GUI do instalador com cliques
# XTest via ctypes (clicar.py baixado do host por http - sem apk).
# Deteccao de mudanca: hash da sub-regiao onde a lista de discos
# aparece (longe do cursor e do relogio). A prova final e a LEITURA
# dos PNGs.
import functools
import hashlib
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, BASE, ppm2png


def hash_regiao(ppm):
    with open(ppm, "rb") as f:
        dados = f.read()
    idx = 0
    for _ in range(3):
        idx = dados.index(b"\n", idx) + 1
    px = dados[idx:]
    W = 1280
    partes = []
    for y in range(60, 240):
        ini = (y * W + 320) * 3
        partes.append(px[ini:ini + 280 * 3])
    return hashlib.md5(b"".join(partes)).hexdigest()


handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                            directory=BASE)
httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899), handler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()

g = Guest([os.path.join(BASE, "teste-a.img"),
           os.path.join(BASE, "teste-b.img")], "gui")
try:
    print("boot:", g.esperar("propria> ", 600), flush=True)
    g.enviar("sair")
    print("root:", g.esperar("MODO TESTE", 60), flush=True)
    time.sleep(20)
    d0 = len(g.texto())
    g.enviar("ls /usr/lib/libXtst.so.6; "
             "wget -q -O /tmp/clicar.py "
             "http://10.0.2.2:8899/clicar.py; echo PEGOU=$?")
    ok = g.esperar("\nPEGOU=", 60, d0)
    seg = g.texto()[d0:]
    print("libXtst+clicar:", ok, "libXtst.so.6" in seg, flush=True)
    g.enviar("DISPLAY=:0 sh -c 'cd /opt/propria && nohup "
             "./propria-c apps/instalador.propria "
             ">/tmp/gui.log 2>&1 &'; echo GUILANCADO")
    g.esperar("GUILANCADO", 30)
    time.sleep(6)
    p1 = os.path.join(BASE, "gui-tela1.ppm")
    g.screendump(p1)
    h1 = hash_regiao(p1)
    mudou = False
    for tent in range(4):
        g.enviar("DISPLAY=:0 python3 /tmp/clicar.py 60 303; "
                 "echo CLIQUEI")
        g.esperar("CLIQUEI", 30)
        time.sleep(3)
        p2 = os.path.join(BASE, "gui-tela2-discos.ppm")
        g.screendump(p2)
        if hash_regiao(p2) != h1:
            mudou = True
            break
        print("clique", tent, "sem mudanca", flush=True)
    print("TELA2:", mudou, flush=True)
    ppm2png(p1, os.path.join(BASE, "gui-tela1.png"))
    ppm2png(p2, os.path.join(BASE, "gui-tela2-discos.png"))
    if mudou:
        # escolhe sdb na lista e continua -> tela3
        g.enviar("DISPLAY=:0 python3 /tmp/clicar.py 120 130; "
                 "echo OK1")
        g.esperar("OK1", 30)
        time.sleep(2)
        g.enviar("DISPLAY=:0 python3 /tmp/clicar.py 60 335; "
                 "echo OK2")
        g.esperar("OK2", 30)
        time.sleep(3)
        p3 = os.path.join(BASE, "gui-tela3-particoes.ppm")
        g.screendump(p3)
        ppm2png(p3, os.path.join(BASE, "gui-tela3-particoes.png"))
        print("TELA3 capturada", flush=True)
finally:
    g.desligar()
    httpd.shutdown()
