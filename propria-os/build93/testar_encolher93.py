#!/usr/bin/env python3
# Prova extra: modo ENCOLHER (+ firmware=ambos, ESP) e boot UEFI.
# Disco C: Debian ext4 de 6 GiB + ~2 GiB livres (insuficiente sem
# encolher). Plano: encolher sdb1 -> 3072 MiB, firmware=ambos.
# Depois: boot BIOS pelo C e tentativa de boot UEFI (OVMF).
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import Guest, BASE, SENHA, nota, resultados
import testar_instalador93 as T

A = os.path.join(BASE, "teste-a.img")
C = os.path.join(BASE, "teste-c.img")

# --- instalacao (encolher) ---
g = Guest([A, C], "enc")
try:
    nota("encolher: boot live", g.esperar("propria> ", 600))
    g.enviar("sair")
    nota("encolher: root", g.esperar("MODO TESTE", 60))
    time.sleep(2)
    g.enviar("printf 'disco=sdb\\nmodo=encolher\\n"
             "particao_encolher=sdb1\\nencolher_para_mib=3072\\n"
             "firmware=ambos\\n"
             "confirmar_destruicao=INSTALAR\\nconfirmacao=sdb\\n"
             "arquivo_senha=/tmp/senha93.txt\\n"
             "status=/tmp/instalador-status.txt\\n' "
             "> /tmp/plano93.ini; "
             "printf '" + SENHA + "\\n' > /tmp/senha93.txt; "
             "chmod 600 /tmp/senha93.txt; echo PLANO-OK")
    nota("encolher: plano", g.esperar("PLANO-OK", 30))
    g.enviar("python3 /opt/propria/sistema/instalador/instalar.py "
             "/tmp/plano93.ini > /tmp/inst.log 2>&1; "
             "echo INSTALOU=$?; cat /tmp/instalador-status.txt")
    ok = g.esperar("\nINSTALOU=", 3000)
    import re
    m = re.search(r"\nINSTALOU=(\d+)", g.texto())
    nota("encolher: instalar.py exit 0",
         ok and bool(m) and m.group(1) == "0")
    d0 = len(g.texto())
    g.enviar("cat /tmp/inst.log; echo FIMLOG")
    g.esperar("\nFIMLOG", 60, d0)
    print("ENCLOG:", g.texto()[d0:][-2000:], flush=True)
    with open(os.path.join(BASE, "logs-encolher.txt"), "w") as f:
        f.write(g.texto())
finally:
    g.desligar()

# --- boot BIOS pelo C ---
g = Guest([C], "encb")
try:
    ok = g.esperar("propria> ", 600)
    nota("encolher: sistema instalado (encolhido) boota BIOS", ok)
    if ok:
        g.enviar("sair")
        g.esperar("MODO TESTE", 60)
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("mkdir -p /mnt/deb; mount -o ro /dev/sda1 /mnt/deb; "
                 "cat /mnt/deb/DEBIAN-MARCA.txt; "
                 "grep sda1 /proc/partitions; echo FIMDEB")
        g.esperar("\nFIMDEB", 60, d0)
        seg = g.texto()[d0:]
        nota("encolher: Debian integra apos encolher",
             "DEBIAN-FALSO-MARCA-93" in seg)
        print("PARTS:", seg[-500:], flush=True)
        with open(os.path.join(BASE, "logs-encolher-boot.txt"),
                  "w") as f:
            f.write(g.texto())
finally:
    g.desligar()

ok = sum(1 for _, r in resultados if r)
print("RESULTADO-ENCOLHER: %d/%d" % (ok, len(resultados)), flush=True)
