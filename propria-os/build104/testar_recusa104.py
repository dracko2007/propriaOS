# Aceite focal 9.1.2 (v2): recusa de instalar no disco de boot + botao
# Fechar da tela 5, com esperas por ASSENTAMENTO de tela (o framebuffer
# para de mudar) entre os cliques - a v1 dessincronizava porque as
# transicoes de tela neste ambiente sao mais lentas que os sleeps fixos.
import functools
import hashlib
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, "/home/hatch/workspace/propria-os/build104")
from testar_instalador93 import Guest, nota, resultados, ppm2png
from testar_gui101 import clicar, lancar_gui, digitar

BASE = "/home/hatch/workspace/propria-os/build104"
A = os.path.join(BASE, "boot912t.img")
D = os.path.join(BASE, "disco-d.img")

_handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                             directory=BASE)
_httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899), _handler)
threading.Thread(target=_httpd.serve_forever, daemon=True).start()


def md5_tela(g, nome="assenta"):
    p = os.path.join(BASE, nome + ".ppm")
    g.screendump(p)
    with open(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def dump(g, nome):
    p = os.path.join(BASE, nome + ".ppm")
    g.screendump(p)
    ppm2png(p, os.path.join(BASE, nome + ".png"))


def assentar(g, mudou_de=None, limite=90):
    """Espera o framebuffer parar de mudar (2 leituras iguais) e, se
    mudou_de foi dado, exige que a tela final seja diferente dele."""
    anterior = None
    t0 = time.time()
    while time.time() - t0 < limite:
        atual = md5_tela(g)
        if atual == anterior and (mudou_de is None or atual != mudou_de):
            return atual
        anterior = atual
        time.sleep(4)
    return anterior


def clicar_e_assentar(g, x, y, tentativas=3):
    for _ in range(tentativas):
        antes = md5_tela(g)
        clicar(g, x, y)
        depois = assentar(g, mudou_de=antes, limite=60)
        if depois != antes:
            return True
        time.sleep(3)
    return False


def main():
    g = Guest([A, D], "gr")
    try:
        d0 = len(g.texto())
        nota("boot live (propria>)", g.esperar("propria> ", 1800, d0))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 300))
        g.enviar("wget -q -O /tmp/clicar.py http://10.0.2.2:8899/clicar.py; "
                 "ls /tmp/clicar.py; echo FETCHOK")
        nota("clicar.py disponivel no guest",
             g.esperar("\nFETCHOK", 120))
        lancar_gui(g)
        time.sleep(10)
        assentar(g, limite=120)
        nota("tela 1 -> tela 2 (Instalar)",
             clicar_e_assentar(g, 115, 345))
        nota("escolheu sda (disco de boot)",
             clicar_e_assentar(g, 120, 62))
        dump(g, "recusa2-t2-sda")
        nota("tela 2 -> rede (Continuar)",
             clicar_e_assentar(g, 75, 363))
        nota("rede -> particoes (Continuar cabo)",
             clicar_e_assentar(g, 75, 363))
        nota("particoes -> senha (Continuar livre)",
             clicar_e_assentar(g, 80, 392))
        dump(g, "recusa2-t4")
        clicar(g, 150, 94)   # campo senha
        time.sleep(2)
        digitar(g, "abc")
        clicar(g, 150, 164)  # campo repita
        time.sleep(2)
        digitar(g, "abc")
        clicar(g, 125, 309)  # campo confirmacao (geometria 9.1.2)
        time.sleep(2)
        digitar(g, "sda")
        assentar(g, limite=60)
        dump(g, "recusa2-t4-preenchida")
        clicar_e_assentar(g, 104, 399)  # INSTALAR AGORA
        time.sleep(10)
        assentar(g, limite=90)
        dump(g, "recusa2-t5-erro")
        d0 = len(g.texto())
        g.enviar("cat /tmp/instalador-status.txt; echo FIMSTATUS")
        g.esperar("\nFIMSTATUS", 30, d0)
        seg = g.texto()[d0:]
        print("STATUS:", seg[-300:], flush=True)
        nota("instalacao no disco de boot recusada (ERRO)",
             "ERRO" in seg)
        fechou = False
        for y in (287, 256):
            clicar(g, 70, y)
            time.sleep(4)
            d0 = len(g.texto())
            g.enviar("pgrep -f instalador.propria; echo PGREPRC=$?")
            g.esperar("PGREPRC=", 30, d0)
            seg = g.texto()[d0:]
            print("PGREP(y=%d):" % y, seg[-200:], flush=True)
            if "PGREPRC=1" in seg:
                fechou = True
                break
        dump(g, "recusa2-desktop-limpo")
        nota("processo do instalador encerrou apos o Fechar", fechou)
    finally:
        g.desligar()
    resultados("RECUSA104")


if __name__ == "__main__":
    main()
