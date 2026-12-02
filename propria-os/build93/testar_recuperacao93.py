#!/usr/bin/env python3
# Aceite ADICIONAL da Etapa 4: MODO RECUPERACAO.
# 1) instala em B (modo livre); 2) boota B, planta MARCA-DADOS na
# particao de dados e registra o md5 do usuarios.shadow;
# 3) corrompe B pelo live A: apaga /boot/vmlinuz-lts, estraga o
# grub.cfg e apaga o shell do sistema na raiz instalada;
# 4) roda a recuperacao pelo live A (plano modo=recuperacao);
# 5) boota B: shell responde, senha vale (SMB), marcas intactas,
# shadow inalterado, assistente nao rodou.
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, BASE, SENHA

A = os.path.join(BASE, "teste-a.img")
B = os.path.join(BASE, "teste-b.img")
resultados = []


def nota(nome, ok):
    resultados.append((nome, ok))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)


def root_shell(g):
    g.enviar("sair")
    return g.esperar("MODO TESTE", 60)


# ---------- 1) instalacao ----------
g = Guest([A, B], "r1")
try:
    nota("rec: boot live", g.esperar("propria> ", 600))
    nota("rec: root", root_shell(g))
    time.sleep(2)
    g.enviar("printf 'disco=sdb\\nmodo=livre\\n"
             "confirmar_destruicao=INSTALAR\\nconfirmacao=sdb\\n"
             "arquivo_senha=/tmp/senha93.txt\\n"
             "status=/tmp/instalador-status.txt\\n' "
             "> /tmp/plano93.ini; "
             "printf '" + SENHA + "\\n' > /tmp/senha93.txt; "
             "chmod 600 /tmp/senha93.txt; echo PLANO-OK")
    nota("rec: plano", g.esperar("PLANO-OK", 30))
    g.enviar("python3 /opt/propria/sistema/instalador/instalar.py "
             "/tmp/plano93.ini > /tmp/inst.log 2>&1; echo INSTALOU=$?")
    ok = g.esperar("\nINSTALOU=", 3000)
    m = re.search(r"\nINSTALOU=(\d+)", g.texto())
    nota("rec: instalacao exit 0",
         ok and bool(m) and m.group(1) == "0")
finally:
    g.desligar()

# ---------- 2) marca nos dados + md5 do shadow ----------
md5_antes = ""
g = Guest([B], "r2")
try:
    nota("rec: B boota (pre-corrupcao)", g.esperar("propria> ", 600))
    nota("rec: root em B", root_shell(g))
    time.sleep(2)
    d0 = len(g.texto())
    g.enviar("echo 'MARCA-DADOS-93 arquivo do usuario' > "
             "/opt/propria/dados/midia/MARCA-DADOS.txt; "
             "md5sum /opt/propria/dados/.config/usuarios.shadow; "
             "echo FIMMARCA")
    g.esperar("\nFIMMARCA", 30, d0)
    seg = g.texto()[d0:]
    m = re.search(r"([0-9a-f]{32})\s+/opt/propria/dados", seg)
    md5_antes = m.group(1) if m else ""
    nota("rec: marca plantada e md5 do shadow registrado",
         "MARCA-DADOS" not in seg and bool(md5_antes))
    print("MD5-ANTES:", md5_antes, flush=True)
finally:
    g.desligar()

# ---------- 3) corrupcao deliberada ----------
g = Guest([A, B], "r3")
try:
    nota("rec: boot live p/ corromper", g.esperar("propria> ", 600))
    nota("rec: root", root_shell(g))
    time.sleep(2)
    d0 = len(g.texto())
    g.enviar("mkdir -p /mnt/x; mount /dev/sdb3 /mnt/x; "
             "rm /mnt/x/boot/vmlinuz-lts; "
             "printf 'isto nao e um grub.cfg valido\\n' > "
             "/mnt/x/boot/grub/grub.cfg; "
             "rm /mnt/x/opt/propria/sistema/propria_os.propria; "
             "ls /mnt/x/boot/; echo CORROMPIDO")
    nota("rec: estrago aplicado (kernel+grub.cfg+shell)",
         g.esperar("\nCORROMPIDO", 60, d0))
    g.enviar("umount /mnt/x; sync")
    time.sleep(3)
finally:
    g.desligar()

# ---------- 4) recuperacao pelo live ----------
g = Guest([A, B], "r4")
try:
    nota("rec: boot live p/ recuperar", g.esperar("propria> ", 600))
    nota("rec: root", root_shell(g))
    time.sleep(2)
    g.enviar("printf 'disco=sdb\\nmodo=recuperacao\\n"
             "confirmacao=sdb\\n"
             "status=/tmp/instalador-status.txt\\n' "
             "> /tmp/plano-rec.ini; echo PLANO-OK")
    nota("rec: plano de recuperacao", g.esperar("PLANO-OK", 30))
    g.enviar("python3 /opt/propria/sistema/instalador/instalar.py "
             "/tmp/plano-rec.ini > /tmp/rec.log 2>&1; "
             "echo RECUPEROU=$?; cat /tmp/instalador-status.txt")
    ok = g.esperar("\nRECUPEROU=", 3000)
    m = re.search(r"\nRECUPEROU=(\d+)", g.texto())
    nota("rec: recuperacao exit 0",
         ok and bool(m) and m.group(1) == "0")
    nota("rec: status CONCLUIDO de recuperacao",
         "CONCLUIDO: recuperacao terminada" in g.texto())
    d0 = len(g.texto())
    g.enviar("tail -6 /tmp/rec.log; echo FIMREC")
    g.esperar("\nFIMREC", 30, d0)
    print("RECLOG:", g.texto()[d0:][-1200:], flush=True)
finally:
    g.desligar()

# ---------- 5) verificacao ----------
g = Guest([B], "r5")
try:
    ok = g.esperar("propria> ", 600)
    nota("rec: B VOLTA A BOOTAR pelo disco", ok)
    nota("rec: assistente nao rodou na volta",
         "primeira inicializacao" not in g.texto())
    g.enviar("versao")
    nota("rec: shell responde 9.1", g.esperar("Propria OS 9.1", 30))
    nota("rec: root em B", root_shell(g))
    time.sleep(2)
    d0 = len(g.texto())
    g.enviar("cat /opt/propria/dados/midia/MARCA-DADOS.txt; "
             "md5sum /opt/propria/dados/.config/usuarios.shadow; "
             "ls /opt/propria/dados/.config/senha-definida; "
             "echo FIMVER")
    g.esperar("\nFIMVER", 30, d0)
    seg = g.texto()[d0:]
    nota("rec: MARCA-DADOS intacta", "MARCA-DADOS-93" in seg)
    nota("rec: marca senha-definida presente",
         "senha-definida" in seg)
    m = re.search(r"([0-9a-f]{32})\s+/opt/propria/dados", seg)
    nota("rec: usuarios.shadow INALTERADO (senha nao refeita)",
         bool(m) and m.group(1) == md5_antes)
    d0 = len(g.texto())
    g.enviar("mkdir -p /mnt/deb; mount -o ro /dev/sda1 /mnt/deb; "
             "cat /mnt/deb/DEBIAN-MARCA.txt; echo FIMDEB")
    g.esperar("\nFIMDEB", 60, d0)
    nota("rec: Debian falso integro",
         "DEBIAN-FALSO-MARCA-93" in g.texto()[d0:])
    d0 = len(g.texto())
    g.enviar("smbclient //127.0.0.1/dados -U nas%" + SENHA +
             " -c 'ls' 2>&1 | head -6; echo FIMSMB")
    g.esperar("\nFIMSMB", 90, d0)
    seg = g.texto()[d0:]
    nota("rec: SMB aceita a senha ORIGINAL da instalacao",
         "midia" in seg and "NT_STATUS_LOGON_FAILURE" not in seg)
    with open(os.path.join(BASE, "logs-recuperacao.txt"), "w") as f:
        f.write(g.texto())
finally:
    g.desligar()

ok = sum(1 for _, r in resultados if r)
print("RESULTADO-RECUPERACAO: %d/%d" % (ok, len(resultados)),
      flush=True)
