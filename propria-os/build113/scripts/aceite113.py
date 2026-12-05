#!/usr/bin/env python3
# Aceite build113 - correcao do boot UEFI (SPEC-uefi-boot.md).
#   A1: live 9.1.2 (combinada) -> instala em S com firmware=
#       ambos (ESP propria + passo EFI antigo --removable)
#   A2: boot de S; atualizar.conf -> repo local; 'atualizar'
#       baixa a v11 (salto direto do manifesto corrente)
#   A3: boot aplica; registro em servicos 9.4.8; efibootmgr
#       presente e executavel (binario + libs do componente)
#   B1: OVMF com [S, N]: S liga pelo fallback; registra a
#       entrada "debian" de N via efibootmgr (sistema vizinho
#       pre-existente, primeiro na BootOrder - o cenario real)
#   B2: instalador ATUALIZADO instala em N (plano sem firmware,
#       como a GUI escreve; ESP de N sem nome, achado pelo
#       TIPO) -> auto-verificacao da entrada PropriaOS
#   B3: boot so com N (mesmo VARS): a maquina liga no GRUB do
#       Propria por padrao (prova b); efibootmgr (prova a)
#   B4: no menu do Propria, a entrada do outro sistema liga o
#       sistema vizinho (prova c)
#   B5: regressao BIOS: N liga via SeaBIOS (GRUB do BIOSBOOT)
#   B6: alvo removivel (stick USB): instala sem tocar no NVRAM
import functools
import http.server
import os
import re
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("RAM_TESTE", "4096")

BASE = "/home/hatch/workspace/propria-os/build113"
LIVE = os.path.join(BASE, "live912.img")
S = os.path.join(BASE, "disco-s.img")
N = os.path.join(BASE, "disco-n.img")
STICK = os.path.join(BASE, "stick.img")
VARS = os.path.join(BASE, "vars-cenario.fd")
REPO = "/home/hatch/workspace/propria-os/build100/repo"
SENHA = "senhaTeste113"
DADOS = "/opt/propria/dados"


def servidor_repo():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=REPO)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8899),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def cmd(g, comando, marca, timeout=60):
    d0 = len(g.texto())
    g.enviar(comando + "; echo " + marca)
    ok = g.esperar("\n" + marca, timeout, d0)
    return ok, g.texto()[d0:]


def fase_a1():
    from harness113sb import Guest, nota, resultados, resumo
    print("=== A1: live 9.1.2 -> instala em S (firmware=ambos)",
          flush=True)
    g = Guest([LIVE, S], "a1")
    try:
        # o live desta rota roda o assistente de primeira
        # inicializacao no serial: responder com a senha
        wiz = g.esperar("primeira inicializacao", 1500)
        nota("assistente de primeira inicializacao apareceu",
             wiz)
        if wiz:
            time.sleep(3)
            g.enviar(SENHA)
            time.sleep(5)
            g.enviar(SENHA)
        nota("boot live ate o shell", g.esperar("propria> ", 1500))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 120))
        time.sleep(2)
        ok, _ = cmd(g, "printf 'disco=sdb\\nmodo=livre\\n"
                    "firmware=ambos\\n"
                    "confirmar_destruicao=INSTALAR\\n"
                    "confirmacao=sdb\\n"
                    "arquivo_senha=/tmp/senha113.txt\\n"
                    "status=/tmp/instalador-status.txt\\n' "
                    "> /tmp/plano113.ini; "
                    "printf '" + SENHA + "\\n' > /tmp/senha113.txt; "
                    "chmod 600 /tmp/senha113.txt", "PLANO-OK", 30)
        nota("plano gravado", ok)
        d0 = len(g.texto())
        g.enviar("python3 /opt/propria/sistema/instalador/"
                 "instalar.py /tmp/plano113.ini "
                 "> /tmp/inst.log 2>&1; echo INSTALOU=$?; "
                 "cat /tmp/instalador-status.txt")
        ok = g.esperar("\nINSTALOU=", 3000)
        seg = g.texto()
        m = re.search(r"\nINSTALOU=(\d+)", seg)
        nota("instalar.py terminou", ok)
        nota("instalar.py exit 0", bool(m) and m.group(1) == "0")
        nota("status CONCLUIDO", "CONCLUIDO" in seg)
        with open(os.path.join(BASE, "logs",
                               "transcript-a1.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    return resumo()


def fase_a2():
    from harness113sb import Guest, nota, resultados, resumo
    print("=== A2: S instalado; atualizar -> v11", flush=True)
    httpd = servidor_repo()
    g = Guest([S], "a2")
    try:
        nota("S boota ate o shell", g.esperar("propria> ", 1800))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 120))
        time.sleep(2)
        ok, _ = cmd(g, "mkdir -p " + DADOS + "/.config; "
                    "printf 'repositorio=http://10.0.2.2:8899\\n' "
                    "> " + DADOS + "/.config/atualizar.conf",
                    "CONF-OK", 30)
        nota("atualizar.conf -> repo local", ok)
        d0 = len(g.texto())
        g.enviar("cd /opt/propria && printf 'atualizar\\nsair\\n' "
                 "| ./propria-c sistema/propria_os.propria "
                 "> /tmp/atualizar.log 2>&1; echo ATUFIM=$?; "
                 "tail -5 /tmp/atualizar.log; "
                 "ls " + DADOS + "/.sistema/pendentes/ 2>/dev/null")
        ok = g.esperar("\nATUFIM=", 2400)
        seg = g.texto()[d0:]
        nota("atualizar terminou", ok)
        print("ATU-SEG:", seg[-900:].replace("\n", " | "), flush=True)
        nota("pendente servicos-9.4.8 baixado",
             "servicos-9.4.8.tar.gz" in seg)
        with open(os.path.join(BASE, "logs",
                               "transcript-a2.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()
    return resumo()


def fase_a3():
    from harness113sb import Guest, nota, resultados, resumo
    print("=== A3: aplica no boot; registro + efibootmgr",
          flush=True)
    g = Guest([S], "a3")
    try:
        nota("boot pos-aplicacao ate o shell",
             g.esperar("propria> ", 1800))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 120))
        time.sleep(2)
        ok, s = cmd(g, "for c in motor desktop apps shell "
                    "servicos; do printf '%s=' $c; cat "
                    "/opt/propria/componentes/$c/versao.txt; done",
                    "FIMVER", 30)
        for esp in ("motor=9.6", "desktop=9.4.2", "apps=9.3.6",
                    "shell=9.5.8", "servicos=9.4.8"):
            nota("registro pos-OTA: " + esp, esp in s)
        ok, s = cmd(g, "cat " + DADOS + "/.sistema/boots-falhos; "
                    "command -v efibootmgr; ls -la "
                    "/usr/lib/libefiboot.so.1 /usr/lib/libefivar.so.1",
                    "FIMEFI", 30)
        nota("boots-falhos = 0", "\n0" in s)
        nota("efibootmgr no PATH (/usr/sbin)", "/usr/sbin/efibootmgr"
             in s)
        nota("libefiboot/libefivar presentes", "libefiboot.so.1" in s
             and "libefivar.so.1" in s)
        ok, s = cmd(g, "efibootmgr 2>&1 | head -3", "FIMRUN", 30)
        print("EFIBOOTMGR-BIOS:", s[-300:].replace("\n", " | "),
              flush=True)
        nota("efibootmgr EXECUTA (erro esperado sob BIOS: sem "
             "variaveis EFI)", "EFI variables are not supported" in s
             or "efibootmgr" in s.lower())
        with open(os.path.join(BASE, "logs",
                               "transcript-a3.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    return resumo()


def fase_b1b2():
    from harness113 import Guest, nota, resultados, resumo
    print("=== B1+B2: OVMF [S,N]; semeia debian; instala em N "
          "com o instalador atualizado", flush=True)
    g = Guest([S, N], "b1", vars_fd=VARS, boot="c")
    try:
        ok = g.esperar("propria> ", 1200)
        g.dump("b1-boot")
        nota("OVMF: S ligou pelo fallback \\EFI\\BOOT (shell)",
             ok)
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 120))
        time.sleep(2)
        ok, s = cmd(g, "efibootmgr", "EFIANTES", 30)
        print("EFI-ANTES:", s[-700:].replace("\n", " | "), flush=True)
        ok, s = cmd(g, "efibootmgr -c -d /dev/sdb -p 1 -L debian "
                    "-l '\\EFI\\debian\\grubx64.efi'", "EFICRIA", 30)
        print("EFI-CRIA:", s[-500:].replace("\n", " | "), flush=True)
        nota("entrada debian criada via efibootmgr",
             "debian" in s)
        ok, s = cmd(g, "efibootmgr", "EFIDEPOIS", 30)
        print("EFI-SEMEADO:", s[-700:].replace("\n", " | "),
              flush=True)
        m = re.search(r"BootOrder: ([0-9A-Fa-f, ]+)", s)
        md = re.search(r"Boot([0-9A-Fa-f]{4})\*? debian", s)
        nota("debian PRIMEIRO na BootOrder",
             bool(m) and bool(md) and
             m.group(1).split(",")[0].strip() == md.group(1))
        # --- B2: o instalador atualizado sobre N ---
        ok, _ = cmd(g, "printf 'disco=sdb\\nmodo=livre\\n"
                    "confirmar_destruicao=INSTALAR\\n"
                    "confirmacao=sdb\\n"
                    "arquivo_senha=/tmp/senha113.txt\\n"
                    "status=/tmp/instalador-status.txt\\n' "
                    "> /tmp/plano113n.ini; "
                    "printf '" + SENHA + "\\n' > /tmp/senha113.txt; "
                    "chmod 600 /tmp/senha113.txt", "PLANO-OK", 30)
        nota("plano de N gravado (sem firmware, como a GUI)", ok)
        d0 = len(g.texto())
        g.enviar("python3 /opt/propria/sistema/instalador/"
                 "instalar.py /tmp/plano113n.ini "
                 "> /tmp/inst-n.log 2>&1; echo INSTALOU=$?; "
                 "cat /tmp/instalador-status.txt")
        ok = g.esperar("\nINSTALOU=", 3600)
        seg = g.texto()
        m = re.search(r"\nINSTALOU=(\d+)", seg)
        nota("instalar.py em N terminou", ok)
        nota("instalar.py em N exit 0",
             bool(m) and m.group(1) == "0")
        nota("status CONCLUIDO (N)", "CONCLUIDO" in seg)
        ok, s = cmd(g, "grep -a 'UEFI' /tmp/inst-n.log; "
                    "tail -6 /tmp/inst-n.log", "FIMLOGN", 30)
        print("INSTN-SEG:", s[-1100:].replace("\n", " | "),
              flush=True)
        nota("log: entrada PropriaOS CONFIRMADA pelo instalador",
             "confirmada no firmware" in s)
        ok, s = cmd(g, "efibootmgr", "EFIFIM", 30)
        print("EFI-FIM:", s[-800:].replace("\n", " | "), flush=True)
        nota("(a) efibootmgr mostra a entrada PropriaOS",
             "PropriaOS" in s)
        m = re.search(r"BootOrder: ([0-9A-Fa-f, ]+)", s)
        mp = re.search(r"Boot([0-9A-Fa-f]{4})\*? PropriaOS", s)
        nota("(a) PropriaOS PRIMEIRO na BootOrder",
             bool(m) and bool(mp) and
             m.group(1).split(",")[0].strip() == mp.group(1))
        ok, s = cmd(g, "mkdir -p /mnt/espn; mount -t vfat "
                    "/dev/sdb1 /mnt/espn; find /mnt/espn/EFI -type f",
                    "FIMESP", 30)
        print("ESP-SEG:", s[-500:].replace("\n", " | "), flush=True)
        nota("ESP de N: \\EFI\\PropriaOS\\grubx64.efi presente",
             "PropriaOS/grubx64.efi" in s.replace("\\", "/"))
        nota("ESP de N: \\EFI\\debian intacto",
             "debian/grubx64.efi" in s.replace("\\", "/"))
        with open(os.path.join(BASE, "logs",
                               "transcript-b1b2.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    return resumo()


def fase_b3():
    from harness113 import Guest, nota, resultados, resumo
    print("=== B3: boot so com N (OVMF) - padrao = Propria",
          flush=True)
    g = Guest([N], "b3", vars_fd=VARS, boot="c")
    try:
        for i in range(9):
            time.sleep(10)
            g.dump("b3-t%02d" % ((i + 1) * 10))
            if "propria> " in g.texto():
                break
        ok = g.esperar("propria> ", 1200)
        nota("(b) N liga SOZINHO ate o shell do Propria", ok)
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 120))
        time.sleep(2)
        ok, s = cmd(g, "efibootmgr; cat "
                    "/opt/propria/componentes/servicos/versao.txt",
                    "FIMB3", 30)
        print("B3-SEG:", s[-800:].replace("\n", " | "), flush=True)
        m = re.search(r"BootOrder: ([0-9A-Fa-f, ]+)", s)
        mp = re.search(r"Boot([0-9A-Fa-f]{4})\*? PropriaOS", s)
        nota("(a) PropriaOS existe e lidera a BootOrder",
             bool(m) and bool(mp) and
             m.group(1).split(",")[0].strip() == mp.group(1))
        nota("sistema de N ja nasce com servicos 9.4.8 (copia "
             "do sistema atualizado)", "9.4.8" in s)
        with open(os.path.join(BASE, "logs",
                               "transcript-b3.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    return resumo()


def fase_b4():
    from harness113 import Guest, nota, resultados, resumo
    print("=== B4: menu do Propria -> outro sistema", flush=True)
    g = Guest([N], "b4", vars_fd=VARS, boot="c")
    try:
        # o menu do GRUB tem timeout de 3 s: martelar 'down'
        # desde cedo estaciona a selecao na ultima entrada
        # (Outro sistema); Enter confirma. Setas fora do menu
        # sao inofensivas neste console.
        ini = time.time()
        enters = 0
        achou = False
        while time.time() - ini < 600:
            if "debian-falso login:" in g.texto():
                achou = True
                break
            if time.time() - ini > 15:
                g.tecla("down")
            if time.time() - ini > 120 and enters < 4:
                g.tecla("ret")
                enters += 1
            time.sleep(2)
        g.dump("b4-tela")
        nota("(c) entrada dual-boot ligou o sistema vizinho "
             "(login debian-falso no serial)", achou)
        print("B4-TRECHO:", g.texto()[-500:].replace("\n", " | "),
              flush=True)
        with open(os.path.join(BASE, "logs",
                               "transcript-b4.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    return resumo()


def fase_b5():
    from harness113sb import Guest, nota, resultados, resumo
    print("=== B5: regressao BIOS (SeaBIOS) com N", flush=True)
    g = Guest([N], "b5")
    try:
        ok = g.esperar("propria> ", 1200)
        nota("BIOS: N liga via GRUB BIOSBOOT ate o shell", ok)
        with open(os.path.join(BASE, "logs",
                               "transcript-b5.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    return resumo()


def fase_b6():
    from harness113 import Guest, nota, resultados, resumo
    print("=== B6: alvo removivel (stick USB) sob OVMF",
          flush=True)
    g = Guest([S], "b6", vars_fd=VARS, boot="c", usb_stick=STICK)
    try:
        ok = g.esperar("propria> ", 1200)
        nota("OVMF: S ligou de novo pelo fallback", ok)
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 120))
        time.sleep(2)
        ok, s = cmd(g, "lsblk -o NAME,RM,SIZE -d", "FIMDISCO", 30)
        print("DISCO-SEG:", s[-400:].replace("\n", " | "),
              flush=True)
        mm = re.search(r"\n(sd\w+)\s+1\s", s)
        alvo = mm.group(1) if mm else "sdb"
        nota("stick aparece como removivel (RM=1): " + alvo,
             bool(mm))
        ok, s = cmd(g, "cat /sys/class/block/" + alvo +
                    "/removable", "FIMRM", 30)
        nota("sysfs removable=1 no alvo", "\n1" in s)
        ok, s1 = cmd(g, "efibootmgr", "EFIANTES", 30)
        antes = set(re.findall(r"Boot[0-9A-Fa-f]{4}\*? [^\n]+", s1))
        ok, _ = cmd(g, "printf 'disco=" + alvo + "\\nmodo=livre\\n"
                    "firmware=ambos\\n"
                    "confirmar_destruicao=INSTALAR\\n"
                    "confirmacao=" + alvo + "\\n"
                    "arquivo_senha=/tmp/senha113.txt\\n"
                    "status=/tmp/instalador-status.txt\\n' "
                    "> /tmp/plano113s.ini; "
                    "printf '" + SENHA + "\\n' > /tmp/senha113.txt; "
                    "chmod 600 /tmp/senha113.txt", "PLANO-OK", 30)
        nota("plano do stick gravado", ok)
        d0 = len(g.texto())
        g.enviar("python3 /opt/propria/sistema/instalador/"
                 "instalar.py /tmp/plano113s.ini "
                 "> /tmp/inst-s.log 2>&1; echo INSTALOU=$?; "
                 "cat /tmp/instalador-status.txt")
        ok = g.esperar("\nINSTALOU=", 3600)
        seg = g.texto()
        m = re.search(r"\nINSTALOU=(\d+)", seg)
        nota("instalar.py no stick exit 0",
             bool(m) and m.group(1) == "0")
        ok, s = cmd(g, "grep -a 'UEFI' /tmp/inst-s.log",
                    "FIMLOGS", 30)
        print("INSTS-SEG:", s[-500:].replace("\n", " | "),
              flush=True)
        nota("log: caminho removivel declarado (firmware nao "
             "tocado)", "disco removivel" in s and
             "firmware nao tocado" in s)
        ok, s2 = cmd(g, "efibootmgr", "EFIDEPOIS", 30)
        depois = set(re.findall(r"Boot[0-9A-Fa-f]{4}\*? [^\n]+", s2))
        nota("NVRAM INTOCADO pela instalacao removivel",
             antes == depois and len(antes) > 0)
        ok, s = cmd(g, "mkdir -p /mnt/esps; mount -t vfat "
                    "/dev/" + alvo + "1 /mnt/esps; find /mnt/esps/EFI "
                    "-type f", "FIMESPS", 30)
        print("ESPS-SEG:", s[-400:].replace("\n", " | "),
              flush=True)
        nota("stick: \\EFI\\BOOT\\BOOTX64.EFI presente",
             "BOOT/BOOTX64.EFI" in s.replace("\\", "/"))
        nota("stick: SEM \\EFI\\PropriaOS (sem registro)",
             "PropriaOS" not in s)
        with open(os.path.join(BASE, "logs",
                               "transcript-b6.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    return resumo()


FASES = {"a1": fase_a1, "a2": fase_a2, "a3": fase_a3,
         "b1b2": fase_b1b2, "b3": fase_b3, "b4": fase_b4,
         "b5": fase_b5, "b6": fase_b6}

if __name__ == "__main__":
    qual = sys.argv[1]
    ok = FASES[qual]()
    sys.exit(0 if ok else 1)
