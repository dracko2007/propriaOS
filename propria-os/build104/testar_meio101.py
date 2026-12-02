#!/usr/bin/env python3
# Aceite 9.1.1 (build104): encolher a particao do MEIO, espelhando
# o layout real do usuario: GPT [EFI, Debian ext4, swap, DADOS]
# sem NENHUM espaco livre.
# Fase 1: live (combinada-teste 9.1.1) + disco D; sondas de
# pre-voo (recusas SEM tocar em nada); instalacao pelo MODO DE
# TESTE encolhendo sdb2 (a do meio) para 3072 MiB, com rede=wifi
# no plano (persistencia da escolha); grub.cfg com dual boot.
# Host, entre fases: hashes byte a byte de EFI/swap/DADOS
# conferem com disco-d-meta.json; GPT nova como esperado.
# Fase 2: boot SO pelo disco D: Propria 9.1.1 sobe, senha vale
# (SMB), Debian integra (marca + e2fsck limpo), DADOS integro
# (marca + hash do arquivo aleatorio), rede.conf no dados.
import hashlib
import json
import os
import struct
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, nota, resultados, ppm2png

BASE = "/home/hatch/workspace/propria-os/build104"
A = os.path.join(BASE, "teste-a.img")
D = os.path.join(BASE, "disco-d.img")
META = json.load(open(os.path.join(BASE, "disco-d-meta.json")))
SENHA = "senhaTeste911"
WIFISENHA = "senhaWifi123"


def sha256_regiao(caminho, first, last):
    m = hashlib.sha256()
    with open(caminho, "rb") as f:
        f.seek(first * 512)
        restam = (last - first + 1) * 512
        while restam > 0:
            b = f.read(min(1 << 20, restam))
            if not b:
                break
            m.update(b)
            restam -= len(b)
    return m.hexdigest()


def ler_gpt_host(caminho):
    partes = {}
    with open(caminho, "rb") as f:
        f.seek(2 * 512)
        entries = f.read(128 * 128)
    for i in range(128):
        e = entries[i * 128:(i + 1) * 128]
        if e[0:16] == b"\x00" * 16:
            continue
        first, last = struct.unpack_from("<QQ", e, 32)
        nome = e[56:128].decode("utf-16-le", "replace").rstrip("\x00")
        partes[i + 1] = (first, last, nome)
    return partes


def fase1():
    print("=== FASE 1: live + disco D; recusas; encolher o MEIO",
          flush=True)
    g = Guest([A, D], "m1")
    try:
        nota("boot live (propria>)", g.esperar("propria> ", 600))
        g.enviar("versao")
        nota("banner Propria OS 9.1.1", g.esperar("Propria OS 9.1.1", 30))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        # --- sondas: ferramentas de Wi-Fi no live ---
        d0 = len(g.texto())
        g.enviar("for f in /usr/sbin/wpa_supplicant /usr/sbin/wpa_cli "
                 "/usr/sbin/ip /sbin/ip; do [ -e $f ] && "
                 "echo \"TEM $f\" || echo \"FALTA $f\"; done; "
                 "command -v ifconfig; "
                 "wpa_supplicant -v 2>&1 | head -1; echo FIMPROBE")
        g.esperar("\nFIMPROBE", 30, d0)
        seg = g.texto()[d0:]
        print("PROBE:", seg[-500:], flush=True)
        nota("wpa_supplicant presente no live",
             "TEM /usr/sbin/wpa_supplicant" in seg)
        nota("wpa_cli presente no live", "TEM /usr/sbin/wpa_cli" in seg)
        # --- recusas de pre-voo (NAO podem tocar em nada) ---
        recusas = [
            ("sdb1", "512",
             "recusa: encolher particao FAT (sdb1)"),
            ("sdb3", "512",
             "recusa: encolher swap (sdb3)"),
            ("sdb4", "6000",
             "recusa: encolher liberando pouco (sdb4 p/ 6000)"),
        ]
        for alvo, para, nome in recusas:
            d0 = len(g.texto())
            g.enviar(
                "printf 'disco=sdb\\nmodo=encolher\\n"
                "particao_encolher=%s\\nencolher_para_mib=%s\\n"
                "confirmar_destruicao=INSTALAR\\nconfirmacao=sdb\\n"
                "arquivo_senha=/tmp/senha911.txt\\n"
                "status=/tmp/st-recusa.txt\\n' > /tmp/plano-recusa.ini; "
                "printf '%s\\n' > /tmp/senha911.txt; "
                "chmod 600 /tmp/senha911.txt; "
                "python3 /opt/propria/sistema/instalador/instalar.py "
                "/tmp/plano-recusa.ini > /tmp/recusa.log 2>&1; "
                "echo RC=$?; cat /tmp/st-recusa.txt; echo FIMRECUSA"
                % (alvo, para, SENHA))
            ok = g.esperar("\nFIMRECUSA", 600, d0)
            seg = g.texto()[d0:]
            print("RECUSA %s: %s" % (alvo, seg[-300:]), flush=True)
            nota(nome, ok and "ERRO:" in seg)
        # --- instalacao de verdade: encolher sdb2 (o MEIO) ---
        d0 = len(g.texto())
        g.enviar(
            "printf 'disco=sdb\\nmodo=encolher\\n"
            "particao_encolher=sdb2\\nencolher_para_mib=3072\\n"
            "firmware=ambos\\n"
            "confirmar_destruicao=INSTALAR\\nconfirmacao=sdb\\n"
            "arquivo_senha=/tmp/senha911.txt\\n"
            "rede=wifi\\nwifi_ssid=RedeTeste\\n"
            "arquivo_wifi=/tmp/wifi911.txt\\n"
            "status=/tmp/instalador-status.txt\\n' "
            "> /tmp/plano911.ini; "
            "printf '" + SENHA + "\\n' > /tmp/senha911.txt; "
            "printf '" + WIFISENHA + "\\n' > /tmp/wifi911.txt; "
            "chmod 600 /tmp/senha911.txt /tmp/wifi911.txt; "
            "echo PLANO-OK")
        nota("plano do aceite gravado", g.esperar("PLANO-OK", 30, d0))
        g.enviar("python3 /opt/propria/sistema/instalador/instalar.py "
                 "/tmp/plano911.ini > /tmp/inst.log 2>&1; "
                 "echo INSTALOU=$?; cat /tmp/instalador-status.txt")
        ok = g.esperar("\nINSTALOU=", 3000)
        seg = g.texto()
        nota("instalar.py terminou", ok)
        import re
        m = re.search(r"\nINSTALOU=(\d+)", seg)
        nota("instalar.py exit 0", bool(m) and m.group(1) == "0")
        nota("status CONCLUIDO", "CONCLUIDO" in seg)
        d0 = len(g.texto())
        g.enviar("tail -40 /tmp/inst.log; echo FIMLOG")
        g.esperar("\nFIMLOG", 30, d0)
        seglog = g.texto()[d0:]
        print("INSTLOG:", seglog[-2500:], flush=True)
        nota("dual boot detectado no log", "dual boot:" in seglog)
        nota("senha do Wi-Fi NAO esta no log da instalacao",
             WIFISENHA not in seglog.replace(
                 "tail -40 /tmp/inst.log", ""))
        # --- grub.cfg e rede.conf no disco instalado ---
        d0 = len(g.texto())
        g.enviar("mkdir -p /mnt/raiz /mnt/dd; "
                 "mount -o ro /dev/sdb7 /mnt/raiz; "
                 "cat /mnt/raiz/boot/grub/grub.cfg; echo FIMGRUB")
        g.esperar("\nFIMGRUB", 60, d0)
        seg = g.texto()[d0:]
        print("GRUBCFG:", seg[-1200:], flush=True)
        nota("grub.cfg tem o Propria OS 9.1.1",
             'menuentry "Propria OS 9.1.1"' in seg)
        nota("grub.cfg tem a entrada do outro sistema (Debian)",
             "Debian 12 falso (aceite 9.1.1) (dual boot)" in seg)
        nota("grub.cfg usa o kernel do outro sistema",
             "vmlinuz-6.1.0-falso" in seg)
        d0 = len(g.texto())
        g.enviar("mount -o ro /dev/sdb8 /mnt/dd; "
                 "cat /mnt/dd/.config/rede.conf; "
                 "stat -c 'MODO=%a' /mnt/dd/.config/rede.conf; "
                 "echo FIMREDE")
        g.esperar("\nFIMREDE", 60, d0)
        seg = g.texto()[d0:]
        print("REDECONF:", seg[-500:], flush=True)
        nota("rede.conf gravado no alvo com o SSID escolhido",
             "wifi_ssid=RedeTeste" in seg)
        nota("rede.conf com modo 600", "MODO=600" in seg)
        with open(os.path.join(BASE, "logs-meio-fase1.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()


def checagens_host():
    print("=== HOST: integridade byte a byte + GPT nova", flush=True)
    partes = ler_gpt_host(D)
    print("GPT D agora:", partes, flush=True)
    meta = {p["nome"]: p for p in META["particoes"]}
    for nome in ("EFI", "SWAP", "DADOS"):
        p = meta[nome]
        h = sha256_regiao(D, p["first"], p["last"])
        nota("regiao %s BYTE A BYTE intacta" % nome, h == p["sha256"])
    nota("particao Debian encolheu para 3072 MiB",
         partes[2][1] - partes[2][0] + 1 == 3072 * 2048)
    nota("swap nao se moveu",
         (partes[3][0], partes[3][1]) ==
         (meta["SWAP"]["first"], meta["SWAP"]["last"]))
    nota("DADOS (fim) nao se moveu",
         (partes[4][0], partes[4][1]) ==
         (meta["DADOS"]["first"], meta["DADOS"]["last"]))
    nomes = [partes[k][2] for k in sorted(partes)]
    nota("novas particoes na lacuna (ESP/BIOSBOOT/RAIZ/DADOS)",
         nomes[4:] == ["ESP", "BIOSBOOT", "PROPRIA_RAIZ",
                       "PROPRIA_DADOS"])
    if len(partes) >= 8:
        nota("lacuna comeca logo apos a particao encolhida",
             partes[5][0] == partes[2][1] + 1)
        nota("lacuna termina onde a swap comeca",
             partes[8][1] == partes[3][0] - 1)


def fase2():
    print("=== FASE 2: boot SO pelo disco D instalado", flush=True)
    g = Guest([D], "m2")
    try:
        # tenta flagrar o menu do GRUB (prova visual do dual boot)
        ini = time.time()
        dumps = 0
        while time.time() - ini < 75 and dumps < 8:
            g.screendump(os.path.join(BASE, "grub-%d.ppm" % dumps))
            dumps += 1
            time.sleep(6)
            if "propria> " in g.texto():
                break
        for i in range(dumps):
            ppm2png(os.path.join(BASE, "grub-%d.ppm" % i),
                    os.path.join(BASE, "grub-%d.png" % i))
        ok = g.esperar("propria> ", 600)
        nota("sistema instalado boota sozinho ate o shell", ok)
        txt = g.texto()
        nota("assistente NAO rodou", "primeira inicializacao"
             not in txt)
        g.enviar("versao")
        nota("versao Propria OS 9.1.1",
             g.esperar("Propria OS 9.1.1", 30))
        g.enviar("sair")
        nota("console root (MODO TESTE)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("mkdir -p /mnt/deb; mount -o ro /dev/sda2 /mnt/deb; "
                 "cat /mnt/deb/DEBIAN-MARCA.txt; echo FIMDEB")
        g.esperar("\nFIMDEB", 60, d0)
        seg = g.texto()[d0:]
        nota("Debian do MEIO integra (arquivo-marca)",
             META["marca_debian"].strip() in seg)
        d0 = len(g.texto())
        g.enviar("e2fsck -n /dev/sda2 > /tmp/fsck.txt 2>&1; "
                 "echo FSCKRC=$?; tail -3 /tmp/fsck.txt; echo FIMFSCK")
        g.esperar("\nFIMFSCK", 120, d0)
        seg = g.texto()[d0:]
        print("FSCK:", seg[-400:], flush=True)
        nota("fsck da particao encolhida LIMPO (exit 0)",
             "FSCKRC=0" in seg)
        d0 = len(g.texto())
        g.enviar("mkdir -p /mnt/dad; mount -o ro /dev/sda4 /mnt/dad; "
                 "cat /mnt/dad/DADOS-MARCA.txt; "
                 "sha256sum /mnt/dad/aleatorio.bin; echo FIMDAD")
        g.esperar("\nFIMDAD", 60, d0)
        seg = g.texto()[d0:]
        nota("DADOS do fim integra (arquivo-marca)",
             META["marca_dados"].strip() in seg)
        nota("arquivo aleatorio de DADOS com o hash original",
             META["hash_aleatorio"] in seg)
        d0 = len(g.texto())
        g.enviar("grep wifi_ssid /opt/propria/dados/.config/rede.conf; "
                 "echo FIMCONF")
        g.esperar("\nFIMCONF", 30, d0)
        seg = g.texto()[d0:]
        nota("rede.conf presente no sistema instalado (SSID)",
             "wifi_ssid=RedeTeste" in seg)
        d0 = len(g.texto())
        g.enviar("smbclient //127.0.0.1/dados -U nas%" + SENHA +
                 " -c 'ls' 2>&1 | head -8; echo FIMSMB")
        g.esperar("\nFIMSMB", 90, d0)
        seg = g.texto()[d0:]
        nota("SMB aceita nas com a senha criada na instalacao",
             "midia" in seg and "NT_STATUS_LOGON_FAILURE" not in seg)
        with open(os.path.join(BASE, "logs-meio-fase2.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()


if __name__ == "__main__":
    fase1()
    checagens_host()
    fase2()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO MEIO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
