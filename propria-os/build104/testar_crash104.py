#!/usr/bin/env python3
# Reproducao do crash 9.1.1 em hardware real (build104):
# boot por DISCO (combinada = pendrive) + disco interno espelhando
# o layout do usuario (disco-e: EFI fat, Debian ext4 235G no meio,
# swap, DADOS 203G de fs desconhecido).
# Caminho: GUI -> Wi-Fi de verdade (hwsim) -> Conectar (WIFIOK) ->
# Continuar -> tela de particoes. Na 9.1.1 o processo MORRE nessa
# transicao (temporizador orfao da tela 9 dispara no laco da tela 3
# e o mudar_texto num elemento da janela fechada chama die()).
# Comparacao: o caminho Cabo chega na tela 3 vivo.
# Uso: testar_crash104.py [wifi|cabo|ambos] [img_boot] [rotulo]
import functools
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, nota, resultados, ppm2png
from testar_gui101 import clicar, lancar_gui, digitar, dump

BASE = "/home/hatch/workspace/propria-os/build104"
BOOT = os.path.join(BASE, "boot911.img")
E = os.path.join(BASE, "disco-e.img")
WIFISENHA = "senhaWifi123"
ROT = "911"


def preparar(g):
    nota("boot live (propria>)", g.esperar("propria> ", 1800))
    g.enviar("sair")
    nota("MODO TESTE (root)", g.esperar("MODO TESTE", 300))
    time.sleep(2)
    d0 = len(g.texto())
    g.enviar("wget -q -O /tmp/clicar.py "
             "http://10.0.2.2:8898/clicar.py; "
             "wget -q -O /tmp/ap-teste.sh "
             "http://10.0.2.2:8898/ap-teste.sh; "
             "wget -q -O /tmp/dhcp-teste.py "
             "http://10.0.2.2:8898/dhcp-teste.py; "
             "ls /tmp/clicar.py /tmp/ap-teste.sh "
             "/tmp/dhcp-teste.py; echo FETCHOK")
    g.esperar("FETCHOK", 180, d0)


def diagnostico(g):
    # o que a sessao live segura no disco-alvo (sdb) ANTES do
    # instalador: montagens (pcmanfm mount_on_startup=1) e swap
    time.sleep(10)
    d0 = len(g.texto())
    g.enviar("echo '-- swaps:'; cat /proc/swaps; "
             "echo '-- mounts do sdb:'; grep '^/dev/sdb' "
             "/proc/mounts; echo '-- fim'; echo DIAGOK")
    g.esperar("DIAGOK", 120, d0)
    print("DIAG:", g.texto()[d0:][-700:], flush=True)


def ap_no_ar(g):
    d0 = len(g.texto())
    g.enviar("sh /tmp/ap-teste.sh; echo FIMAP")
    g.esperar("\\nFIMAP", 300, d0)
    ok = False
    for _ in range(10):
        d0 = len(g.texto())
        g.enviar("wpa_cli -i wlan1 status | grep wpa_state; "
                 "echo STAP")
        g.esperar("\\nSTAP", 60, d0)
        if "wpa_state=COMPLETED" in g.texto()[d0:]:
            ok = True
            break
        time.sleep(3)
    nota("AP hwsim no ar", ok)


def estado_processo(g):
    d0 = len(g.texto())
    g.enviar("pgrep -f instalador.propria | head -1; "
             "grep -c 'elemento invalido' /tmp/gui.log; "
             "tail -2 /tmp/gui.log; echo PROCST")
    g.esperar("PROCST", 120, d0)
    seg = g.texto()[d0:]
    print("PROCST:", seg[-500:], flush=True)
    linhas = [l.strip() for l in seg.splitlines() if l.strip()]
    vivo = any(l.isdigit() for l in linhas)
    return vivo, seg


def fluxo(nome, modo):
    g = Guest([BOOT, E], nome)
    try:
        preparar(g)
        diagnostico(g)
        if modo == "wifi":
            ap_no_ar(g)
        lancar_gui(g)
        clicar(g, 100, 333)  # Instalar o Propria OS
        time.sleep(8)
        clicar(g, 120, 82)   # sdb (disco-e, o interno)
        time.sleep(10)
        clicar(g, 80, 360)   # Continuar -> rede
        time.sleep(3)
        if modo == "wifi":
            clicar(g, 245, 168)  # Wi-Fi (escaneia)
            time.sleep(30)
            dump(g, ROT + "-t9-lista")
            clicar(g, 120, 62)   # RedeTeste
            clicar(g, 150, 238)  # campo senha
            digitar(g, WIFISENHA)
            clicar(g, 430, 234)  # Conectar
            time.sleep(45)
            dump(g, ROT + "-t9-conectado")
            clicar(g, 80, 398)   # Continuar -> particoes (O CLIQUE)
        else:
            clicar(g, 80, 360)   # Continuar (cabo) -> particoes
        time.sleep(20)
        dump(g, ROT + "-" + modo + "-pos-continuar")
        vivo, seg = estado_processo(g)
        nota("[%s] instalador VIVO apos Continuar" % modo, vivo)
        nota("[%s] sem erro de elemento invalido no gui.log" % modo,
             "elemento invalido" not in seg)
        with open(os.path.join(BASE, "logs-crash104-%s.txt" % modo),
                  "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()


def main():
    global BOOT, ROT
    modo = sys.argv[1] if len(sys.argv) > 1 else "ambos"
    if len(sys.argv) > 2:
        BOOT = sys.argv[2]
    if len(sys.argv) > 3:
        ROT = sys.argv[3]
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8898), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        if modo in ("wifi", "ambos"):
            for tent in range(3):
                try:
                    fluxo("cw", "wifi")
                    break
                except (BrokenPipeError, ConnectionResetError,
                        OSError) as e:
                    print("TENTATIVA %d morreu (%s) - de novo" %
                          (tent + 1, e), flush=True)
                    time.sleep(20)
        if modo in ("cabo", "ambos"):
            fluxo("cc", "cabo")
    finally:
        httpd.shutdown()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO CRASH104: %d/%d" % (ok, len(resultados)),
          flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()
