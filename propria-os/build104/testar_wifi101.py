#!/usr/bin/env python3
# Aceite Wi-Fi 9.1.1 (focalizado): AP falso via mac80211_hwsim.
#  1. console: ap-teste.sh sobe o AP (wlan1); wpa_cli status do
#     AP tem de mostrar COMPLETED;
#  2. console: rede.sh escanear lista "RedeTeste";
#  3. console: rede.sh conectar (o MESMO codigo que a GUI usa)
#     associa e recebe IP 192.168.77.x (WIFIOK);
#  4. GUI: instalador -> rede -> Wi-Fi -> a lista mostra
#     RedeTeste (screenshot) -> escolhe, digita a senha,
#     Conectar -> status "Conectado ... IP 192.168.77.x"
#     (screenshot).
import functools
import hashlib
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, nota, resultados, ppm2png
from testar_gui101 import clicar, lancar_gui, digitar, dump

BASE = "/home/hatch/workspace/propria-os/build104"
A = os.path.join(BASE, "teste-a.img")
D = os.path.join(BASE, "disco-d.img")
WIFISENHA = "senhaWifi123"


def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = Guest([A, D], "w1")
    try:
        nota("boot live (propria>)", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("wget -q -O /tmp/clicar.py "
                 "http://10.0.2.2:8899/clicar.py; "
                 "wget -q -O /tmp/ap-teste.sh "
                 "http://10.0.2.2:8899/ap-teste.sh; "
                 "wget -q -O /tmp/dhcp-teste.py "
                 "http://10.0.2.2:8899/dhcp-teste.py; "
                 "ls /tmp/clicar.py /tmp/ap-teste.sh "
                 "/tmp/dhcp-teste.py; echo FETCHOK")
        g.esperar("FETCHOK", 60, d0)
        # ---------- 1. AP no ar ----------
        d0 = len(g.texto())
        g.enviar("sh /tmp/ap-teste.sh; echo FIMAP")
        g.esperar("\nFIMAP", 120, d0)
        seg = g.texto()[d0:]
        print("AP:", seg[-600:], flush=True)
        ap_ok = False
        for _ in range(10):
            d0 = len(g.texto())
            g.enviar("wpa_cli -i wlan1 status | grep wpa_state; "
                     "echo STAP")
            g.esperar("\nSTAP", 20, d0)
            if "wpa_state=COMPLETED" in g.texto()[d0:]:
                ap_ok = True
                break
            time.sleep(3)
        nota("AP hwsim no ar (wpa_state=COMPLETED no wlan1)", ap_ok)
        # ---------- 2. escanear pelo console ----------
        scan_ok = False
        for _ in range(3):
            d0 = len(g.texto())
            g.enviar("/opt/propria/sistema/rede.sh escanear; "
                     "echo FIMSCAN")
            g.esperar("\nFIMSCAN", 90, d0)
            seg = g.texto()[d0:]
            print("SCAN:", seg[-400:], flush=True)
            if "RedeTeste" in seg:
                scan_ok = True
                break
            time.sleep(5)
        nota("escanear lista a RedeTeste", scan_ok)
        # ---------- 3. conectar pelo console ----------
        d0 = len(g.texto())
        g.enviar("printf 'ssid=RedeTeste\\nsenha=" + WIFISENHA +
                 "\\n' > /tmp/conectar.txt; chmod 600 "
                 "/tmp/conectar.txt; "
                 "/opt/propria/sistema/rede.sh conectar "
                 "/tmp/conectar.txt; echo FIMCON")
        g.esperar("\nFIMCON", 120, d0)
        seg = g.texto()[d0:]
        print("CONECTAR:", seg[-400:], flush=True)
        nota("conectar devolve WIFIOK com IP do AP",
             "WIFIOK:192.168.77." in seg)
        d0 = len(g.texto())
        g.enviar("wpa_cli -i wlan0 status | grep -E "
                 "'wpa_state|ip_address'; "
                 "/opt/propria/sistema/rede.sh estado; echo FIMST")
        g.esperar("\nFIMST", 30, d0)
        seg = g.texto()[d0:]
        print("ESTADO:", seg[-300:], flush=True)
        nota("estado gravado: wifi/RedeTeste/IP",
             "wifi|RedeTeste|192.168.77." in seg)
        # ---------- 4. GUI ----------
        time.sleep(10)
        lancar_gui(g)
        clicar(g, 100, 333)  # Instalar
        time.sleep(3)
        clicar(g, 120, 82)   # sdb
        time.sleep(5)
        clicar(g, 80, 360)   # Continuar -> rede
        time.sleep(3)
        dump(g, "wifi101-t8-rede")
        clicar(g, 245, 168)  # Wi-Fi (escaneia)
        time.sleep(14)
        dump(g, "wifi101-t9-lista")
        clicar(g, 120, 62)   # RedeTeste (unica rede)
        clicar(g, 150, 238)  # campo senha
        digitar(g, WIFISENHA)
        clicar(g, 430, 234)  # Conectar
        time.sleep(25)
        dump(g, "wifi101-t9-conectado")
        d0 = len(g.texto())
        g.enviar("/opt/propria/sistema/rede.sh estado; echo FIMGUI")
        g.esperar("\nFIMGUI", 30, d0)
        seg = g.texto()[d0:]
        print("ESTADO POS-GUI:", seg[-300:], flush=True)
        nota("apos a GUI, estado segue wifi/RedeTeste",
             "wifi|RedeTeste|" in seg)
        clicar(g, 390, 398)  # Cancelar
        with open(os.path.join(BASE, "logs-wifi101.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()


if __name__ == "__main__":
    main()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO WIFI101: %d/%d" % (ok, len(resultados)),
          flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
