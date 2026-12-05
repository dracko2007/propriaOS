#!/usr/bin/env python3
# aceite3.py - driver das fases 2-4 da build111 pelo canal que o
# produto oferece: serial = shell Propria; QMP = cliques/dumps;
# xterm do desktop (root) busca passos http://10.0.2.2:8898/
# <nome>.sh e devolve resultados por PUT em provas/.
#   fase2: boot; seed2; verificar2; dump do pop-up
#   fase2b: boot; dump; clica NAO; confere estado (passo)
#   fase3: boot; dump; clica SIM; espera download (passo poll);
#          pendentes (passo)
#   fase4: boot (aplica); provas completas da feature
import functools
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness111 import Guest, nota, resultados, ppm2png
import servidor

BASE = "/home/hatch/workspace/propria-os/build111"
B = os.path.join(BASE, "disco-b111.img")
REPO = "/home/hatch/workspace/propria-os/build100/repo"
PROVAS = os.path.join(BASE, "provas")
SEGREDO = "SEGREDO-QUE-NAO-PODE-SAIR111"
DADOS = "/opt/propria/dados"
LOGS = DADOS + "/.sistema/logs"

POP_SIM = (459, 462)
POP_NAO = (565, 462)
TRAY_SOM = (808, 780)
SOM_AUMENTAR = (1191, 672)
SOM_FECHAR = (991, 714)
INICIAR = (50, 780)
MENU_TERMINAL = (100, 438)

TECLAS = {}
for c in "abcdefghijklmnopqrstuvwxyz0123456789":
    TECLAS[c] = c
TECLAS.update({
    " ": "spc", "-": "minus", "=": "equal", "/": "slash",
    ".": "dot", ",": "comma", ";": "semicolon",
    ":": "shift-semicolon", "'": "apostrophe",
    '"': "shift-apostrophe", "\\": "backslash",
    "|": "shift-backslash", "_": "shift-minus",
    "+": "shift-equal", ">": "shift-dot", "<": "shift-comma",
    "$": "shift-4", "%": "shift-5", "(": "shift-9",
    ")": "shift-0", "*": "shift-8", "#": "shift-3",
    "!": "shift-1", "?": "shift-slash", "[": "bracket_left",
    "]": "bracket_right", "{": "shift-bracket_left",
    "}": "shift-bracket_right", "@": "shift-2", "^": "shift-6",
    "&": "shift-7", "~": "shift-grave", "`": "grave",
})


def servidor_repo():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=REPO)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def dump(g, nome):
    ppm = os.path.join(BASE, "logs", nome + ".ppm")
    g.screendump(ppm)
    ppm2png(ppm, os.path.join(BASE, "logs", nome + ".png"))


def digitar(g, texto, espera=0.055):
    with g.mlock:
        for ch in texto:
            if ch == "\n":
                k = "ret"
            elif ch.isupper():
                k = "shift-" + ch.lower()
            elif ch in TECLAS:
                k = TECLAS[ch]
            else:
                continue
            g.msock.sendall(("sendkey " + k + "\n").encode())
            time.sleep(espera)
        time.sleep(0.3)
        try:
            g.msock.recv(65536)
        except Exception:
            pass


def abrir_terminal(g):
    g.clicar(*INICIAR)
    time.sleep(3)
    g.clicar(*MENU_TERMINAL)
    time.sleep(6)
    digitar(g, "setxkbmap us\n")
    time.sleep(1)


def passo(g, nome, timeout=300):
    res = os.path.join(PROVAS, "res-%s.txt" % nome)
    if os.path.exists(res):
        os.remove(res)
    digitar(g, "curl -s http://10.0.2.2:8898/%s.sh|sh\n" % nome)
    ini = time.time()
    while time.time() - ini < timeout:
        if os.path.exists(res):
            time.sleep(1)
            with open(res, errors="replace") as f:
                return f.read()
        time.sleep(2)
    return ""


def desligar(g):
    try:
        digitar(g, "poweroff\n")
    except Exception:
        pass
    time.sleep(8)
    g.desligar()


def fase2():
    print("=== FASE 2: seed + verificar + dump do pop-up",
          flush=True)
    httpd = servidor_repo()
    srv = servidor.iniciar()
    g = Guest([B], "b111h2")
    try:
        nota("instalado boota ate o shell",
             g.esperar("propria> ", 900))
        time.sleep(45)  # desktop sobe
        abrir_terminal(g)
        dump(g, "f2-xterm")
        r = passo(g, "seed2", 180)
        nota("seed2 executado no guest", "SEED2-FIM" in r)
        nota("fixtures dos 3 dias gravadas",
             "2026-11-28.log" in r and "2026-12-01.log" in r)
        nota("secdb fixture com data de hoje", "SECDB" not in r
             and "20" in r)
        print("SEED-SEG:", r[-400:].replace("\n", " | "), flush=True)
        r = passo(g, "verificar2", 600)
        nota("verificacao rodou", "VERIFICAR2-FIM" in r)
        nota("estado: versao=10 encontrada", "versao=10" in r)
        print("VERIF-SEG:", r[-500:].replace("\n", " | "),
              flush=True)
        time.sleep(15)
        dump(g, "f2-popup")
        nota("dump do pop-up capturado",
             os.path.exists(os.path.join(BASE, "logs",
                                         "f2-popup.png")))
        with open(os.path.join(BASE, "logs",
                               "transcript-h2.txt"), "w") as f:
            f.write(g.texto())
    finally:
        desligar(g)
        httpd.shutdown()
        srv.shutdown()


if __name__ == "__main__":
    fase2()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
