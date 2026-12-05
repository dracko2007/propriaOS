#!/usr/bin/env python3
# Adendo S1 - smoke de Wi-Fi REAL com o shell 9.5.7 assado:
# AP WPA2 via mac80211_hwsim (fixture ap-teste.sh +
# dhcp-teste.py dos build104/106) e conexao pelo CAMINHO REAL:
# comando 'wifi conectar' do shell Propria (que chama o
# rede.sh via executar_cmd/popen). Prova ao mesmo tempo:
# (a) o wpa_supplicant embarcado aceita ssid=<hex> + psk=<64
#     hex> (formato build108/H) e ASSOCIA (IP 192.168.77.10);
# (b) o chamador RETORNA (prompt responde depois) - a fase 2
#     residente do udhcpc nao prende o stdout;
# (c) o .wifi-conectar.tmp some apos o consumo.
import base64
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness110 import Guest, nota, resultados

BASE = "/home/hatch/workspace/propria-os/build110"
IMG = os.path.join(BASE, "boot913t.img")
B104 = "/home/hatch/workspace/propria-os/build104"
B106 = "/home/hatch/workspace/propria-os/build106"


def upload(g, local, remoto):
    with open(local, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    d0 = len(g.texto())
    partes = [b64[i:i + 1500] for i in range(0, len(b64), 1500)]
    for i, p in enumerate(partes):
        op = ">" if i == 0 else ">>"
        g.enviar("echo %s %s /tmp/up.b64" % (p, op))
        time.sleep(0.3)
    g.enviar("base64 -d /tmp/up.b64 > %s; echo UPOK-%s"
             % (remoto, os.path.basename(remoto)))
    return g.esperar("\nUPOK-" + os.path.basename(remoto), 30, d0)


def main():
    g = Guest([IMG], "s1")
    try:
        nota("boot ate o shell", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 120))
        time.sleep(2)
        nota("upload ap-teste.sh",
             upload(g, os.path.join(B104, "ap-teste.sh"),
                    "/tmp/ap-teste.sh"))
        nota("upload dhcp-teste.py",
             upload(g, os.path.join(B106, "dhcp-teste.py"),
                    "/tmp/dhcp-teste.py"))
        d0 = len(g.texto())
        g.enviar("sh /tmp/ap-teste.sh; echo APFIM")
        ok = g.esperar("AP-SETUP-FIM", 180, d0)
        seg = g.texto()[d0:]
        nota("AP WPA2 RedeTeste no ar (hwsim)", ok)
        nota("AP em wpa_state=COMPLETED", "COMPLETED" in seg)
        print("AP-SEG:", seg[-500:].replace("\n", " | "),
              flush=True)
        # caminho real: shell Propria de novo (na serial)
        d0 = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c "
                 "sistema/propria_os.propria")
        nota("shell Propria relancado",
             g.esperar("propria> ", 120, d0))
        d0 = len(g.texto())
        g.enviar("wifi listar")
        ok = g.esperar("RedeTeste", 120, d0)
        seg = g.texto()[d0:]
        nota("wifi listar ve a RedeTeste", ok)
        print("LISTAR-SEG:", seg[-400:].replace("\n", " | "),
              flush=True)
        d0 = len(g.texto())
        t0 = time.time()
        g.enviar("wifi conectar RedeTeste")
        g.esperar("Senha da rede", 60, d0)
        g.enviar("senhaWifi123")
        ok = g.esperar("Conectado na rede", 240, d0)
        dt = time.time() - t0
        seg = g.texto()[d0:]
        nota("wifi conectar ASSOCIOU pelo caminho real (shell)",
             ok)
        nota("IP 192.168.77.10 obtido (DHCP do fixture)",
             "192.168.77.10" in seg)
        print("CONECTAR-SEG (%.0fs):" % dt,
              seg[-500:].replace("\n", " | "), flush=True)
        # (b) o chamador retornou: o prompt responde de novo
        d0 = len(g.texto())
        g.enviar("versao")
        nota("prompt responde apos conectar (popen nao travou)",
             g.esperar("Propria OS 9.1.3", 30, d0))
        d0 = len(g.texto())
        g.enviar("wifi")
        g.esperar("192.168.77.10", 60, d0)
        seg = g.texto()[d0:]
        nota("wifi (status) mostra a conexao ativa",
             "RedeTeste" in seg or "192.168.77.10" in seg)
        g.enviar("sair")
        nota("MODO TESTE de volta", g.esperar("MODO TESTE", 120))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("cat /tmp/rede-wpa.conf; echo ---; "
                 "ls /opt/propria/dados/.sistema/"
                 ".wifi-conectar.tmp 2>&1; "
                 "ip addr show wlan0 | grep 'inet '; echo FIMS1")
        g.esperar("\nFIMS1", 60, d0)
        seg = g.texto()[d0:]
        print("WPA-SEG:", seg[-800:].replace("\n", " | "),
              flush=True)
        nota("wpa conf com ssid em HEX sem aspas",
             "ssid=526564655465737465" in seg)
        nota("wpa conf sem ssid/psk entre aspas",
             'ssid="' not in seg and 'psk="' not in seg)
        import re
        nota("wpa conf com psk de 64 hex (PBKDF2)",
             bool(re.search(r"psk=[0-9a-f]{64}", seg)))
        nota(".wifi-conectar.tmp removido apos o consumo",
             ".wifi-conectar.tmp" in seg and
             ("No such file" in seg or "nao existe" in
              seg.lower()))
        nota("wlan0 com 192.168.77.10/24",
             "192.168.77.10/24" in seg)
        with open(os.path.join(BASE, "logs",
                               "transcript-s1.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()
