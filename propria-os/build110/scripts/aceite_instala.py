#!/usr/bin/env python3
# Aceite 9.1.3 - regressao de instalacao completa (caminho com
# cabo, via plano do MODO TESTE, como no fase1 do build104):
# boot live (boot913) + disco B vazio de 8 GiB -> instalar.py ->
# boot so pelo B: shell, versao 9.1.3, auditoria DESLIGADA por
# padrao, artefatos de senha, menuentry do GRUB, versoes dos
# componentes no registro do sistema instalado.
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness110 import Guest, nota, resultados

BASE = "/home/hatch/workspace/propria-os/build110"
A = os.path.join(BASE, "boot913t.img")
B = os.path.join(BASE, "disco-inst.img")
SENHA = "senhaTeste913"


def fase1():
    print("=== FASE 1: live + instalar em B (8 GiB)", flush=True)
    if os.path.exists(B):
        os.remove(B)
    with open(B, "wb") as f:
        f.truncate(8 * 1024 ** 3)
    g = Guest([A, B], "inst1")
    try:
        nota("boot live ate o shell", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("printf 'disco=sdb\\nmodo=livre\\n"
                 "confirmar_destruicao=INSTALAR\\nconfirmacao=sdb\\n"
                 "arquivo_senha=/tmp/senha913.txt\\n"
                 "status=/tmp/instalador-status.txt\\n' "
                 "> /tmp/plano913.ini; "
                 "printf '" + SENHA + "\\n' > /tmp/senha913.txt; "
                 "chmod 600 /tmp/senha913.txt; echo PLANO-OK")
        nota("plano de teste gravado", g.esperar("PLANO-OK", 30, d0))
        g.enviar("python3 /opt/propria/sistema/instalador/"
                 "instalar.py /tmp/plano913.ini "
                 "> /tmp/inst.log 2>&1; echo INSTALOU=$?; "
                 "cat /tmp/instalador-status.txt")
        ok = g.esperar("\nINSTALOU=", 3000)
        seg = g.texto()
        nota("instalar.py terminou", ok)
        import re
        m = re.search(r"\nINSTALOU=(\d+)", seg)
        nota("instalar.py exit 0", bool(m) and m.group(1) == "0")
        nota("status CONCLUIDO", "CONCLUIDO" in seg)
        d0 = len(g.texto())
        g.enviar("tail -15 /tmp/inst.log; echo FIMLOG")
        g.esperar("\nFIMLOG", 30, d0)
        print("INSTLOG:", g.texto()[d0:][-1200:], flush=True)
        with open(os.path.join(BASE, "logs",
                               "transcript-inst1.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()


def fase2():
    print("=== FASE 2: boot so pelo disco instalado", flush=True)
    g = Guest([B], "inst2")
    try:
        ok = g.esperar("propria> ", 600)
        nota("sistema instalado boota sozinho ate o shell", ok)
        txt = g.texto()
        nota("assistente NAO rodou (sem 'primeira inicializacao')",
             "primeira inicializacao" not in txt)
        d0 = len(g.texto())
        g.enviar("versao")
        nota("versao Propria OS 9.1.3",
             g.esperar("Propria OS 9.1.3", 30, d0))
        d0 = len(g.texto())
        g.enviar("auditoria")
        ok = g.esperar("DESLIGADA", 30, d0)
        seg = g.texto()[d0:]
        nota("auditoria DESLIGADA por padrao no instalado", ok)
        print("AUDITORIA-SEG:", seg[-500:].replace("\n", " | "),
              flush=True)
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("for c in motor desktop apps shell servicos; do "
                 "printf '%s=' $c; cat "
                 "/opt/propria/componentes/$c/versao.txt; done; "
                 "echo FIMVER")
        g.esperar("\nFIMVER", 30, d0)
        seg = g.texto()[d0:]
        for esp in ("motor=9.6", "desktop=9.4.1", "apps=9.3.5",
                    "shell=9.5.7", "servicos=9.4.6"):
            nota("registro instalado: " + esp, esp in seg)
        d0 = len(g.texto())
        g.enviar("ls /opt/propria/dados/.config/; echo FIMCFG")
        g.esperar("\nFIMCFG", 30, d0)
        seg = g.texto()[d0:]
        nota("marca senha-definida presente",
             "senha-definida" in seg)
        nota("usuarios.shadow presente", "usuarios.shadow" in seg)
        nota("passdb.tdb presente", "passdb.tdb" in seg)
        nota("filebrowser.db presente", "filebrowser.db" in seg)
        d0 = len(g.texto())
        g.enviar("grep -r " + SENHA + " "
                 "/opt/propria/dados/.config/ "
                 "/opt/propria/dados/.qbit-profile/ 2>/dev/null; "
                 "echo FIMSEC")
        g.esperar("\nFIMSEC", 30, d0)
        seg = g.texto()[d0:]
        nota("senha NAO esta em texto puro no disco instalado",
             SENHA not in seg.split("FIMSEC")[0].replace(
                 "grep -r " + SENHA, ""))
        d0 = len(g.texto())
        g.enviar("grep -h 'menuentry' /boot/grub/grub.cfg "
                 "2>/dev/null | head -3; echo FIMGRUB")
        g.esperar("\nFIMGRUB", 30, d0)
        seg = g.texto()[d0:]
        nota("menuentry do GRUB = Propria OS 9.1.3",
             "Propria OS 9.1.3" in seg)
        print("GRUB-SEG:", seg[-400:].replace("\n", " | "),
              flush=True)
        with open(os.path.join(BASE, "logs",
                               "transcript-inst2.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()


if __name__ == "__main__":
    fase1()
    fase2()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
