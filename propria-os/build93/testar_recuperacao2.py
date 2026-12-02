#!/usr/bin/env python3
# Aceite de recuperacao (continuacao): o disco B ja esta instalado,
# com MARCA-DADOS plantada (md5 do shadow 10c3c10f9c46226486070bc1b13d7f4b)
# e CORROMPIDO (sem vmlinuz, grub.cfg estragado, sem o shell).
# Aqui: roda a recuperacao pelo live A e verifica a volta de B.
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, BASE, SENHA

A = os.path.join(BASE, "teste-a.img")
B = os.path.join(BASE, "teste-b.img")
MD5_ANTES = "10c3c10f9c46226486070bc1b13d7f4b"
resultados = []


def nota(nome, ok):
    resultados.append((nome, ok))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)


g = Guest([A, B], "r4")
try:
    nota("rec: boot live p/ recuperar", g.esperar("propria> ", 600))
    g.enviar("sair")
    nota("rec: root", g.esperar("MODO TESTE", 60))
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
    g.enviar("tail -8 /tmp/rec.log; echo FIMREC")
    g.esperar("\nFIMREC", 30, d0)
    print("RECLOG:", g.texto()[d0:][-1500:], flush=True)
finally:
    g.desligar()

g = Guest([B], "r5")
try:
    ok = g.esperar("propria> ", 600)
    nota("rec: B VOLTA A BOOTAR pelo disco", ok)
    nota("rec: assistente nao rodou na volta",
         "primeira inicializacao" not in g.texto())
    g.enviar("versao")
    nota("rec: shell responde 9.1", g.esperar("Propria OS 9.1", 30))
    g.enviar("sair")
    nota("rec: root em B", g.esperar("MODO TESTE", 60))
    time.sleep(2)
    d0 = len(g.texto())
    g.enviar("cat /opt/propria/dados/midia/MARCA-DADOS.txt; "
             "md5sum /opt/propria/dados/.config/usuarios.shadow; "
             "ls /opt/propria/dados/.config/senha-definida; "
             "echo FIMVER")
    g.esperar("\nFIMVER", 30, d0)
    seg = g.texto()[d0:]
    nota("rec: MARCA-DADOS intacta", "MARCA-DADOS-93" in seg)
    nota("rec: marca senha-definida presente", "senha-definida" in seg)
    m = re.search(r"([0-9a-f]{32})\s+/opt/propria/dados", seg)
    nota("rec: usuarios.shadow INALTERADO (senha nao refeita)",
         bool(m) and m.group(1) == MD5_ANTES)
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
print("RESULTADO-RECUPERACAO2: %d/%d" % (ok, len(resultados)),
      flush=True)
