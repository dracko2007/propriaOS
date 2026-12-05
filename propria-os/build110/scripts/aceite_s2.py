#!/usr/bin/env python3
# Adendo S2 - limpeza dos .tmp no sistema ASSADO (apps 9.3.5
# embarcado), inclusive no CAMINHO DE ERRO.
# Parte A (serial): o consumidor instalar.py (servicos 9.4.6)
# le um plano cujo arquivo_senha e um DIRETORIO (excecao na
# leitura): o instalador-wifi.tmp E o plano tem de sumir pelo
# finally (metodo diferencial da build109).
# Parte B (GUI, loop de interacao por logs/click.txt): fluxos
# de Wi-Fi que FALHAM (senha errada) no instalador (tela 9) e
# nas Configuracoes; no fim, varredura: nenhum instalador-*.tmp
# em /opt/propria e nenhum .wifi-conectar.tmp nos dados.
# Tokens em click.txt: "x y" clica; "t:texto" digita
# (sendkey); "w:seg" espera; "fim" encerra e varre.
import base64
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness110 import Guest, nota, resultados, ppm2png
from aceite_desktop import GuestDesk, dump

BASE = "/home/hatch/workspace/propria-os/build110"
IMG = os.path.join(BASE, "boot913t.img")
B104 = "/home/hatch/workspace/propria-os/build104"
B106 = "/home/hatch/workspace/propria-os/build106"
CLICK = os.path.join(BASE, "logs", "click.txt")

MAPA = {" ": "spc", ".": "dot", ",": "comma", "-": "minus",
        "/": "slash", "_": "shift-minus", ":": "shift-semicolon",
        "@": "shift-2", "!": "shift-1"}


def digitar(g, texto):
    for ch in texto:
        if ch.isupper():
            key = "shift-" + ch.lower()
        elif ch.isdigit() or ch.islower():
            key = ch
        else:
            key = MAPA.get(ch)
        if key:
            g.monitor("sendkey " + key)
            time.sleep(0.05)


def varredura(g, rotulo):
    d0 = len(g.texto())
    g.enviar("ls /opt/propria/*.tmp /tmp/instalador-*.tmp "
             "2>/dev/null; find /opt/propria/dados -name "
             "'*.tmp' 2>/dev/null; ls "
             "/opt/propria/dados/.sistema/ 2>/dev/null; "
             "echo FIMVAR-" + rotulo)
    g.esperar("\nFIMVAR-" + rotulo, 60, d0)
    seg = g.texto()[d0:]
    print("VAR-%s:" % rotulo, seg[-600:].replace("\n", " | "),
          flush=True)
    return seg


def parte_a():
    g = Guest([IMG], "s2a")
    try:
        nota("A: boot ate o shell", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("A: MODO TESTE", g.esperar("MODO TESTE", 120))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("mkdir -p /tmp/senhdir; printf "
                 "'ssid=RedeTeste\\nsenha=qualquer123\\n' > "
                 "/tmp/instalador-wifi.tmp; printf 'disco=sdz\\n"
                 "modo=livre\\narquivo_senha=/tmp/senhdir\\n"
                 "arquivo_wifi=/tmp/instalador-wifi.tmp\\n"
                 "status=/tmp/inst-err-status.txt\\n' > "
                 "/tmp/plano-err.ini; ls -la "
                 "/tmp/instalador-wifi.tmp /tmp/plano-err.ini; "
                 "echo PREOK")
        nota("A: plano de erro montado",
             g.esperar("\nPREOK", 30, d0))
        d0 = len(g.texto())
        g.enviar("python3 /opt/propria/sistema/instalador/"
                 "instalar.py /tmp/plano-err.ini; "
                 "echo INST-EXIT=$?; ls /tmp/instalador-wifi.tmp "
                 "/tmp/plano-err.ini 2>&1; cat "
                 "/tmp/inst-err-status.txt 2>/dev/null; "
                 "echo FIMA")
        g.esperar("\nFIMA", 120, d0)
        seg = g.texto()[d0:]
        print("A-SEG:", seg[-800:].replace("\n", " | "),
              flush=True)
        nota("A: instalar.py saiu com erro (exit != 0)",
             "INST-EXIT=0" not in seg and "INST-EXIT=" in seg)
        nota("A: instalador-wifi.tmp REMOVIDO no caminho de "
             "erro", "/tmp/instalador-wifi.tmp" in seg and
             "No such file" in seg)
        nota("A: plano removido pelo finally",
             "/tmp/plano-err.ini" in seg and
             seg.count("No such file") >= 2)
        with open(os.path.join(BASE, "logs",
                               "transcript-s2a.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()


def parte_b():
    if os.path.exists(CLICK):
        os.remove(CLICK)
    g = GuestDesk([IMG], "s2b")
    try:
        nota("B: boot ate o shell", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("B: MODO TESTE", g.esperar("MODO TESTE", 120))
        time.sleep(2)
        with open(os.path.join(BASE, "scripts", "clicar.py"),
                  "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        d0 = len(g.texto())
        g.enviar("echo %s | base64 -d > /tmp/clicar.py; "
                 "echo CLICAR-OK" % b64)
        nota("B: clicar.py instalado",
             g.esperar("\nCLICAR-OK", 30, d0))
        # AP no ar para as telas de Wi-Fi listarem a RedeTeste
        for local, remoto in (
                (os.path.join(B104, "ap-teste.sh"),
                 "/tmp/ap-teste.sh"),
                (os.path.join(B106, "dhcp-teste.py"),
                 "/tmp/dhcp-teste.py")):
            with open(local, "rb") as f:
                b = base64.b64encode(f.read()).decode()
            d0 = len(g.texto())
            for i in range(0, len(b), 1500):
                op = ">" if i == 0 else ">>"
                g.enviar("echo %s %s /tmp/up.b64"
                         % (b[i:i + 1500], op))
                time.sleep(0.3)
            g.enviar("base64 -d /tmp/up.b64 > %s; echo UPOK"
                     % remoto)
            g.esperar("\nUPOK", 30, d0)
        d0 = len(g.texto())
        g.enviar("sh /tmp/ap-teste.sh; echo APFIM")
        nota("B: AP WPA2 no ar",
             g.esperar("AP-SETUP-FIM", 180, d0))
        g.enviar("chvt 7; echo VT7")
        time.sleep(4)
        g.enviar("DISPLAY=:0 sh -c 'cd /opt/propria && nohup "
                 "./propria-c apps/instalador.propria "
                 ">/tmp/gui-inst.log 2>&1 &'; echo INSTLANCADO")
        g.esperar("INSTLANCADO", 30)
        time.sleep(15)
        dump(g, "913-s2-00")
        print("B: instalador lancado -> dump 913-s2-00.png",
              flush=True)
        passo = 0
        print("B: loop de interacao iniciado (click.txt)",
              flush=True)
        ini = time.time()
        while time.time() - ini < 2400:
            if not os.path.exists(CLICK):
                time.sleep(2)
                continue
            with open(CLICK) as f:
                tok = f.read().strip()
            os.remove(CLICK)
            if tok == "fim":
                break
            passo += 1
            if tok.startswith("cmd:"):
                g.enviar(tok[4:])
                time.sleep(3)
            elif tok.startswith("t:"):
                digitar(g, tok[2:])
                time.sleep(1)
            elif tok.startswith("w:"):
                time.sleep(float(tok[2:]))
            else:
                p = tok.split()
                if len(p) == 2:
                    g.enviar("DISPLAY=:0 python3 /tmp/clicar.py "
                             "%s %s" % (p[0], p[1]))
                    time.sleep(3)
            dump(g, "913-s2-%02d" % passo)
            print("B: passo %d (%s) -> dump 913-s2-%02d.png"
                  % (passo, tok[:40], passo), flush=True)
        nota("B: loop de interacao concluido", True)
        g.enviar("chvt 1; echo VT1")
        time.sleep(2)
        seg = varredura(g, "B")
        nota("B: nenhum instalador-*.tmp sobrando",
             "instalador-" not in seg.split("FIMVAR")[0] or
             ".tmp" not in seg)
        nota("B: nenhum .wifi-conectar.tmp nos dados",
             ".wifi-conectar.tmp" not in seg)
        with open(os.path.join(BASE, "logs",
                               "transcript-s2b.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()


if __name__ == "__main__":
    if "--so-b" in sys.argv:
        parte_b()
    else:
        parte_a()
        if "--so-a" not in sys.argv:
            parte_b()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
