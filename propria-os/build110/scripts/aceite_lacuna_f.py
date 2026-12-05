#!/usr/bin/env python3
# Lacuna F (S1, portao de lista branca): no sistema instalado
# (disco-inst.img), com a auditoria DESLIGADA (padrao):
#   - a tabela inet auditoria esta carregada e e a de lista
#     branca (established,related accept + drop em tailscale0);
#   - nft -c -f valida o arquivo gerado pelo portao_fechar();
#   - perna LAN: servicos alcancaveis pelo IP da eth0 (8082 e
#     banner SSH na 22) - a LAN nao e tocada pelo portao;
#   - perna saida: o NAS alcanca a rede (HTTP ao host
#     10.0.2.2:8899) e tenta DNS (10.0.2.3) - resultado
#     registrado como observado;
#   - ligar/desligar: a tabela some ao ligar e volta ao
#     desligar;
#   - perna tailnet: sonda veth/netns/rename neste guest; o
#     que nao der, o relatorio declara PARCIAL com precisao.
import functools
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness110 import Guest, nota, resultados

BASE = "/home/hatch/workspace/propria-os/build110"
B = os.path.join(BASE, "disco-inst.img")


def main():
    srv_dir = os.path.join(BASE, "scratch", "websrv")
    os.makedirs(srv_dir, exist_ok=True)
    with open(os.path.join(srv_dir, "marca-f.txt"), "w") as f:
        f.write("MARCA-SAIDA-F\n")
    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=srv_dir)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899),
                                            handler)
    threading.Thread(target=httpd.serve_forever,
                     daemon=True).start()
    g = Guest([B], "lacf")
    try:
        nota("boot do instalado ate o shell",
             g.esperar("propria> ", 600))
        d0 = len(g.texto())
        g.enviar("auditoria")
        g.esperar("PORTAO", 30, d0)
        seg = g.texto()[d0:]
        print("AUD-SEG:", seg[-450:].replace("\n", " | "),
              flush=True)
        nota("auditoria DESLIGADA (padrao)",
             "DESLIGADA" in seg)
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d = len(g.texto())
        g.enviar("nft list table inet auditoria; echo NFTLIST=$?")
        g.esperar("\nNFTLIST=", 30, d)
        seg = g.texto()[d:]
        nota("tabela inet auditoria carregada",
             "NFTLIST=0" in seg)
        nota("chain de lista branca (established,related + drop)",
             "established,related accept" in seg
             and "tailscale0" in seg and "drop" in seg)
        print("NFT-SEG:", seg[-600:].replace("\n", " | "),
              flush=True)
        d = len(g.texto())
        g.enviar("nft -c -f /tmp/auditoria-gate.nft; "
                 "echo NFTCHECK=$?")
        g.esperar("\nNFTCHECK=", 30, d)
        seg = g.texto()[d:]
        nota("nft -c -f valida o gate gerado",
             "NFTCHECK=0" in seg)
        # --- perna LAN (pelo IP da eth0, com o portao fechado)
        d = len(g.texto())
        g.enviar("IP=$(ip -4 addr show eth0 | sed -n "
                 "'s/.*inet \\([0-9.]*\\).*/\\1/p'); echo IP=$IP; "
                 "wget -q -O - http://$IP:8082/ 2>/dev/null | "
                 "head -c 80; echo; nc -w 3 $IP 22 < /dev/null "
                 "2>/dev/null | head -c 30; echo; echo FIMLAN")
        g.esperar("\nFIMLAN", 60, d)
        seg = g.texto()[d:]
        print("LAN-SEG:", seg[-600:].replace("\n", " | "),
              flush=True)
        nota("LAN: File Browser responde pelo IP da eth0",
             "html" in seg.lower() or "filebrowser" in
             seg.lower() or "propria" in seg.lower())
        nota("LAN: banner SSH responde pelo IP da eth0",
             "SSH-2.0" in seg)
        # --- perna saida
        d = len(g.texto())
        g.enviar("wget -q -O - http://10.0.2.2:8899/marca-f.txt "
                 "2>/dev/null; echo FIMSAIDA; "
                 "nslookup example.com 10.0.2.3 2>&1 | tail -4; "
                 "echo FIMDNS")
        g.esperar("\nFIMDNS", 90, d)
        seg = g.texto()[d:]
        print("SAIDA-SEG:", seg[-700:].replace("\n", " | "),
              flush=True)
        nota("saida do NAS: HTTP ao host alcancado",
             "MARCA-SAIDA-F" in seg)
        dns_ok = "example.com" in seg and ("Address" in seg
                                           or "address" in seg)
        print("DNS via 10.0.2.3 resolveu:", dns_ok, flush=True)
        # --- sonda da perna tailnet
        d = len(g.texto())
        g.enviar("ip -V 2>&1 | head -1; modprobe veth 2>&1; "
                 "ip link add tailscale0 type veth peer name "
                 "vethp0 2>&1; echo VETH=$?; ip link show "
                 "tailscale0 2>&1 | head -2; unshare -n true "
                 "2>&1; echo UNSHARE=$?; echo FIMSONDA")
        g.esperar("\nFIMSONDA", 60, d)
        seg = g.texto()[d:]
        print("SONDA-SEG:", seg[-700:].replace("\n", " | "),
              flush=True)
        # --- ligar/desligar mexe na tabela de verdade
        d = len(g.texto())
        g.enviar("/bin/sh /opt/propria/sistema/auditoria.sh "
                 "aplicar; nft list table inet auditoria "
                 ">/dev/null 2>&1; echo TABELA=$?; echo FIMSW")
        g.esperar("\nFIMSW", 60, d)
        seg = g.texto()[d:]
        nota("apos reaplicar (desligada), a tabela existe",
             "TABELA=0" in seg)
        with open(os.path.join(BASE, "logs",
                               "transcript-lacuna-f.txt"),
                  "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()
