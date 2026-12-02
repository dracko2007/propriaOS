#!/usr/bin/env python3
# build106 - Fase 1: pop-up de atualizacao (spec do usuario).
# Boot da combinada de teste (9.1.2 + staging com o repo fixture
# v10 local em dados/repo-teste). A verificacao de boot do shell
# (build106) anota o estado; a sessao grafica mostra o pop-up
# "Atualizacao disponivel" com a versao; Nao dispensa; numa
# sessao nova o pop-up volta; Sim roda o 'atualizar' assinado e
# o resultado aparece. As versoes aplicadas sao conferidas na
# Fase 2 (proximo boot).
# Cliques calculados da geometria REAL das janelas (janelas.py).
import functools
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, "/home/hatch/workspace/propria-os/build104")
sys.path.insert(0, "/home/hatch/workspace/propria-os/build106")
sys.argv = [sys.argv[0], "/dev/null"]  # testar_desktop104 le argv[1]
from testar_instalador93 import nota, resultados, ppm2png
from testar_desktop104 import GuestDesk, esperar_x

BASE = "/home/hatch/workspace/propria-os/build106"
BOOT = os.path.join(BASE, "boot106.img")


def dump(g, nome):
    ppm = os.path.join(BASE, "logs", nome + ".ppm")
    g.screendump(ppm)
    ppm2png(ppm, os.path.join(BASE, "logs", nome + ".png"))
    print("DUMP", nome, flush=True)


def clicar_abs(g, x, y, espera=2):
    g.enviar("DISPLAY=:0 python3 /tmp/clicar.py %d %d" % (x, y))
    time.sleep(espera)


def janelas(g):
    """Devolve lista de (x, y, larg, alt, titulo) das janelas."""
    d0 = len(g.texto())
    g.enviar("DISPLAY=:0 python3 /tmp/janelas.py; echo JANFIM")
    if not g.esperar("JANFIM", 60, d0):
        return []
    seg = g.texto()[d0:]
    res = []
    for linha in seg.splitlines():
        partes = linha.strip().split(None, 4)
        if len(partes) == 5 and partes[0].isdigit():
            res.append((int(partes[0]), int(partes[1]),
                        int(partes[2]), int(partes[3]), partes[4]))
    return res


def achar(g, trecho):
    for j in janelas(g):
        if trecho in j[4]:
            return j
    return None


def esperar_janela(g, trecho, timeout=420):
    ini = time.time()
    while time.time() - ini < timeout:
        j = achar(g, trecho)
        if j:
            return j
        time.sleep(10)
    return None


def serial(g, cmd, marca, timeout=120):
    d0 = len(g.texto())
    g.enviar(cmd + "; echo " + marca)
    g.esperar(marca, timeout, d0)
    return g.texto()[d0:]


def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8898),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = GuestDesk([BOOT], "u1")
    try:
        nota("boot live (propria>)", g.esperar("propria> ", 1500))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 300))
        time.sleep(2)
        seg = serial(g, "wget -q -O /tmp/clicar.py "
                     "http://10.0.2.2:8898/clicar.py; "
                     "wget -q -O /tmp/janelas.py "
                     "http://10.0.2.2:8898/janelas.py; "
                     "ls /tmp/clicar.py /tmp/janelas.py",
                     "FETCHOK", 180)
        nota("helpers no guest", "janelas.py" in seg)
        nota("servidor X no ar", esperar_x(g))
        g.enviar("chvt 7; echo CHVTOK")
        g.esperar("CHVTOK", 30)
        # --- a verificacao de boot anota o estado ---
        achou = False
        ini = time.time()
        while time.time() - ini < 700:
            seg = serial(g, "cat /opt/propria/dados/.sistema/"
                         "atualizacao-disponivel.txt", "ESTFIM", 60)
            if "versao=11" in seg:
                achou = True
                break
            time.sleep(20)
        nota("verificacao de boot anotou versao=11", achou)
        print("ESTADO:", seg[-400:], flush=True)
        # --- o pop-up aparece na sessao grafica ---
        jan = esperar_janela(g, "Atualizacao disponivel", 600)
        nota("pop-up de atualizacao abriu", jan is not None)
        time.sleep(3)
        dump(g, "106-upd-1-popup")
        if jan:
            x, y = jan[0], jan[1]
            # botao Nao: interno (130,156), centro ~(x+170, y+171)
            clicar_abs(g, x + 170, y + 171, 3)
            time.sleep(2)
            nota("Nao dispensou o pop-up",
                 achar(g, "Atualizacao disponivel") is None)
            dump(g, "106-upd-2-nao")
        # --- sessao nova: o pop-up volta ---
        serial(g, "pkill -f 'desktop_sess[a]o'; sleep 1; echo MATEI",
               "MATEI", 60)
        time.sleep(10)
        jan = esperar_janela(g, "Atualizacao disponivel", 600)
        nota("pop-up voltou na sessao nova", jan is not None)
        time.sleep(3)
        dump(g, "106-upd-3-popup2")
        if jan:
            x, y = jan[0], jan[1]
            # botao Sim: interno (24,156), centro ~(x+64, y+171)
            clicar_abs(g, x + 64, y + 171, 3)
            # o download roda em segundo plano (log por app)
            ok = False
            ini = time.time()
            while time.time() - ini < 1200:
                seg = serial(g, "cat /tmp/apps/atualizar.log",
                             "LOGFIM", 60)
                if "sera aplicada no proximo boot" in seg:
                    ok = True
                    break
                if "Erro:" in seg:
                    break
                time.sleep(20)
            nota("Sim: atualizar baixou e agendou p/ o boot", ok)
            print("ATUALIZAR.LOG:", seg[-600:], flush=True)
            jan = esperar_janela(g, "baixada", 300)
            nota("janela de resultado apareceu", jan is not None)
            time.sleep(2)
            dump(g, "106-upd-4-resultado")
            if jan:
                clicar_abs(g, jan[0] + 64, jan[1] + 99, 2)
            seg = serial(g, "ls /opt/propria/dados/.sistema/"
                         "pendentes/; cat /opt/propria/dados/"
                         ".sistema/pendentes.json", "PENDFIM", 60)
            print("PENDENTES:", seg[-600:], flush=True)
            nota("pacote apps agendado em pendentes/",
                 "apps" in seg)
        with open(os.path.join(BASE, "logs",
                               "logs-atualizacao106.txt"),
                  "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()


if __name__ == "__main__":
    main()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO ATUALIZACAO106: %d/%d" % (ok, len(resultados)),
          flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
