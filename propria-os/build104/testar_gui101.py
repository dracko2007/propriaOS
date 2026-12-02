#!/usr/bin/env python3
# Aceite GUI 9.1.1 (build104), tres provas numa sessao live:
#  A) Wi-Fi: AP falso via mac80211_hwsim (wlan1, SSID RedeTeste,
#     WPA2) -> instalador: tela de rede -> Wi-Fi -> a rede aparece
#     na lista -> digita a senha (sendkey) -> Conectar -> estado
#     associado com IP 192.168.77.x.
#  B) Plano/identificacao: tela de particoes com TODAS as
#     particoes identificadas (rotulo/fs/tamanho) e a do MEIO
#     (sdb2) selecionada, com o sistema dela identificado
#     ("Debian 12 falso...") nos detalhes - screendumps lidos.
#  C) Erro + Fechar: instalar no disco de boot (sda) -> tela 5
#     mostra ERRO -> botao Fechar -> desktop limpo (sem a janela
#     presa) - screendumps lidos.
#
# Cliques via XTest DENTRO do guest (clicar.py por HTTP): o
# tablet absoluto via QMP nao posiciona nesta sessao (provado
# nas tentativas 1-2: o cursor parava no centro da tela).
# Digitar usa sendkey do monitor HMP (teclado PS/2 - funciona).
import functools
import hashlib
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, nota, resultados, ppm2png

BASE = "/home/hatch/workspace/propria-os/build104"
A = os.path.join(BASE, "teste-a.img")
D = os.path.join(BASE, "disco-d.img")
WIFISENHA = "senhaWifi123"


def dump(g, nome):
    ppm = os.path.join(BASE, nome + ".ppm")
    g.screendump(ppm)
    ppm2png(ppm, os.path.join(BASE, nome + ".png"))
    return hashlib.md5(open(ppm, "rb").read()).hexdigest()


def clicar(g, x, y, espera=2):
    g.enviar("DISPLAY=:0 python3 /tmp/clicar.py %d %d" % (x, y))
    time.sleep(espera)


def lancar_gui(g):
    g.enviar("DISPLAY=:0 sh -c 'cd /opt/propria && nohup "
             "./propria-c apps/instalador.propria "
             ">/tmp/gui.log 2>&1 &'; echo GUILANCADO")
    g.esperar("GUILANCADO", 30)
    time.sleep(6)


def digitar(g, texto):
    for ch in texto:
        if ch.isupper():
            g.monitor("sendkey shift-" + ch.lower())
        elif ch == " ":
            g.monitor("sendkey spc")
        else:
            g.monitor("sendkey " + ch)
        time.sleep(0.15)
    time.sleep(0.5)


def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = Guest([A, D], "g1")
    try:
        nota("boot live (propria>)", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("wget -q -O /tmp/clicar.py "
                 "http://10.0.2.2:8899/clicar.py; "
                 "ls -la /tmp/clicar.py; echo CLICAROK")
        g.esperar("CLICAROK", 60, d0)
        seg = g.texto()[d0:]
        nota("clicar.py disponivel no guest", "clicar.py" in seg)
        # ---------- AP falso via hwsim ----------
        d0 = len(g.texto())
        g.enviar(
            "modprobe mac80211_hwsim radios=2; sleep 3; "
            "ip link set wlan0 address 02:00:00:00:00:01 2>/dev/null; "
            "ip link set wlan1 address 02:00:00:00:00:02 2>/dev/null; "
            "printf 'ctrl_interface=/var/run/wpa_supplicant\\n"
            "network={\\n  ssid=\"RedeTeste\"\\n"
            "  psk=\"" + WIFISENHA + "\"\\n  mode=2\\n"
            "  frequency=2437\\n  key_mgmt=WPA-PSK\\n}\\n' "
            "> /tmp/ap.conf; chmod 600 /tmp/ap.conf; "
            "wpa_supplicant -B -i wlan1 -c /tmp/ap.conf "
            ">>/tmp/ap.log 2>&1; sleep 2; "
            "ip addr add 192.168.77.1/24 dev wlan1; "
            "printf 'start 192.168.77.10\\nend 192.168.77.20\\n"
            "interface wlan1\\nlease_file /tmp/leases\\n' "
            "> /tmp/udhcpd.conf; udhcpd /tmp/udhcpd.conf; sleep 1; "
            "ls /sys/class/net/; echo FIMAP")
        g.esperar("\nFIMAP", 90, d0)
        seg = g.texto()[d0:]
        print("AP:", seg[-500:], flush=True)
        nota("hwsim criou wlan0 e wlan1",
             "wlan0" in seg and "wlan1" in seg)
        time.sleep(15)  # desktop termina de subir
        # ---------- A) Wi-Fi na GUI ----------
        lancar_gui(g)
        dump(g, "gui101-t1-boasvindas")
        clicar(g, 100, 333)  # Instalar o Propria OS
        time.sleep(3)
        dump(g, "gui101-t2-discos")
        clicar(g, 120, 82)   # linha do sdb
        time.sleep(5)        # identificar as particoes
        clicar(g, 80, 360)   # Continuar
        time.sleep(3)
        dump(g, "gui101-t8-rede")
        clicar(g, 245, 168)  # Wi-Fi (dispara o escaneamento)
        time.sleep(14)
        dump(g, "gui101-t9-wifi")
        clicar(g, 120, 62)   # primeira rede da lista
        clicar(g, 150, 238)  # campo senha
        digitar(g, WIFISENHA)
        clicar(g, 430, 234)  # Conectar
        time.sleep(25)
        dump(g, "gui101-t9-conectado")
        clicar(g, 390, 398)  # Cancelar (fecha a GUI)
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("/opt/propria/sistema/rede.sh estado; "
                 "wpa_cli -i wlan0 status 2>/dev/null | "
                 "grep -E 'wpa_state|ssid|ip_address'; echo FIMWIFI")
        g.esperar("\nFIMWIFI", 30, d0)
        seg = g.texto()[d0:]
        print("WIFI ESTADO:", seg[-500:], flush=True)
        nota("Wi-Fi associado via hwsim (wpa_state=COMPLETED)",
             "COMPLETED" in seg)
        nota("IP do Wi-Fi na faixa do AP (192.168.77.)",
             "192.168.77." in seg)
        # ---------- B) plano com a particao do MEIO ----------
        lancar_gui(g)
        clicar(g, 100, 333)  # Instalar
        time.sleep(3)
        clicar(g, 120, 82)   # sdb
        time.sleep(5)
        clicar(g, 80, 360)   # Continuar -> rede
        time.sleep(3)
        clicar(g, 370, 168)  # Sem rede
        clicar(g, 80, 360)   # Continuar -> particoes
        time.sleep(4)
        clicar(g, 340, 64)   # Encolher uma particao ext
        dump(g, "gui101-t3-antes")
        for i, yy in enumerate((150, 172, 194, 216)):
            clicar(g, 120, yy)
            dump(g, "gui101-t3-linha%d" % i)
        clicar(g, 250, 392)  # Cancelar
        time.sleep(2)
        # ---------- C) erro + Fechar ----------
        lancar_gui(g)
        clicar(g, 100, 333)  # Instalar
        time.sleep(3)
        clicar(g, 120, 60)   # sda (disco de boot!)
        time.sleep(5)
        clicar(g, 80, 360)   # Continuar -> rede
        time.sleep(3)
        clicar(g, 80, 360)   # Continuar (cabo) -> particoes
        time.sleep(4)
        dump(g, "gui101-t3-boot")
        clicar(g, 80, 392)   # Continuar (livre) -> senha
        time.sleep(3)
        dump(g, "gui101-t4-senha")
        clicar(g, 150, 94)   # campo senha
        digitar(g, "abc")
        clicar(g, 150, 164)  # campo repita
        digitar(g, "abc")
        clicar(g, 120, 274)  # campo confirmacao
        digitar(g, "sda")
        clicar(g, 100, 368)  # INSTALAR AGORA
        time.sleep(6)
        dump(g, "gui101-t5-erro")
        d0 = len(g.texto())
        g.enviar("cat /tmp/instalador-status.txt; echo FIMSTATUS")
        g.esperar("\nFIMSTATUS", 30, d0)
        seg = g.texto()[d0:]
        print("STATUS:", seg[-300:], flush=True)
        nota("instalacao no disco de boot recusada (ERRO)",
             "ERRO" in seg)
        clicar(g, 70, 256)   # Fechar (o botao novo da tela 5)
        time.sleep(3)
        dump(g, "gui101-desktop-limpo")
        d0 = len(g.texto())
        g.enviar("pgrep -f instalador.propria; echo PGREPRC=$?")
        g.esperar("PGREPRC=", 30, d0)
        seg = g.texto()[d0:]
        print("PGREP:", seg[-200:], flush=True)
        nota("processo do instalador encerrou apos o Fechar",
             "PGREPRC=1" in seg)
        with open(os.path.join(BASE, "logs-gui101.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()


if __name__ == "__main__":
    main()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO GUI101: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
