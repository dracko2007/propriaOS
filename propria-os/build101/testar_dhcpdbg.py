#!/usr/bin/env python3
# Depuracao do DHCP do aceite Wi-Fi: sobe o AP, associa o
# cliente a mao (wpa_cli) e roda o udhcpc VERBOSO em primeiro
# plano; mostra tambem o log do servidor DHCP de teste.
import functools
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest

BASE = "/home/hatch/workspace/propria-os/build101"
A = os.path.join(BASE, "teste-a.img")
D = os.path.join(BASE, "disco-d.img")


def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = Guest([A, D], "dbg")
    try:
        print("boot:", g.esperar("propria> ", 600), flush=True)
        g.enviar("sair")
        print("root:", g.esperar("MODO TESTE", 60), flush=True)
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("wget -q -O /tmp/ap-teste.sh "
                 "http://10.0.2.2:8899/ap-teste.sh; "
                 "wget -q -O /tmp/dhcp-teste.py "
                 "http://10.0.2.2:8899/dhcp-teste.py; "
                 "sh /tmp/ap-teste.sh; echo FIMAP")
        g.esperar("\nFIMAP", 120, d0)
        print("AP:", g.texto()[d0:][-500:], flush=True)
        time.sleep(8)
        d0 = len(g.texto())
        g.enviar("cat /tmp/dhcp.log; ps aux | grep -c dhcp; "
                 "echo FIMLOG")
        g.esperar("\nFIMLOG", 30, d0)
        print("DHCPLOG:", g.texto()[d0:][-600:], flush=True)
        d0 = len(g.texto())
        g.enviar("/opt/propria/sistema/rede.sh escanear; "
                 "wpa_cli -i wlan0 add_network; echo FIMESC")
        g.esperar("\nFIMESC", 90, d0)
        print("ESCANEAR+ADD:", g.texto()[d0:][-400:], flush=True)
        d0 = len(g.texto())
        g.enviar("wpa_cli -i wlan0 set_network 0 ssid "
                 "'\"RedeTeste\"'; wpa_cli -i wlan0 set_network 0 "
                 "psk '\"senhaWifi123\"'; wpa_cli -i wlan0 "
                 "enable_network 0; sleep 8; wpa_cli -i wlan0 "
                 "status | grep -E 'wpa_state|ssid'; echo FIMASSOC")
        g.esperar("\nFIMASSOC", 60, d0)
        print("ASSOC:", g.texto()[d0:][-400:], flush=True)
        d0 = len(g.texto())
        g.enviar("udhcpc -i wlan0 -n -f -v -t 4 -T 3 2>&1 | "
                 "head -20; echo FIMDHCP")
        g.esperar("\nFIMDHCP", 120, d0)
        print("UDHCPC:", g.texto()[d0:][-1200:], flush=True)
        d0 = len(g.texto())
        g.enviar("cat /tmp/dhcp.log; echo FIMLOG2")
        g.esperar("\nFIMLOG2", 30, d0)
        print("DHCPLOG2:", g.texto()[d0:][-600:], flush=True)
    finally:
        g.desligar()
        httpd.shutdown()


if __name__ == "__main__":
    main()
