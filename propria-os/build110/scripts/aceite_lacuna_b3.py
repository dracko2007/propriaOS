#!/usr/bin/env python3
# Lacuna B, leitura sysfs: boot do disco-inst (16 GiB, ja
# expandido nas passadas B/B2) e leitura direta de
# /sys/class/block/sda3/size (o df das passadas mostrou a
# fonte /dev/sda3) para conferir com a GPT no host.
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness110 import Guest, nota, resultados

BASE = "/home/hatch/workspace/propria-os/build110"
B = os.path.join(BASE, "disco-inst.img")


def gpt(img):
    r = subprocess.run(["python3", os.path.join(
        BASE, "scripts", "gptcheck.py"), img],
        capture_output=True, text=True)
    return json.loads(r.stdout)


def main():
    g = Guest([B], "lacb3")
    try:
        nota("boot ate o shell", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d = len(g.texto())
        g.enviar("cat /sys/class/block/sda3/size; "
                 "grep sda3 /proc/partitions; echo FIMB3")
        g.esperar("\nFIMB3", 60, d)
        seg = g.texto()[d:]
        print("SEG-B3:", seg[-400:].replace("\n", " | "),
              flush=True)
        import re
        m = re.search(r"\n(\d{6,})\s*\n", seg)
        sysfs = int(m.group(1)) if m else -1
    finally:
        g.desligar()
    d1 = gpt(B)
    dados = [p for p in d1["primaria"]["particoes"]
             if p["nome"] == "PROPRIA_DADOS"][0]
    print("GPT: dados setores=%d integra=%s sysfs=%d"
          % (dados["setores"], d1["integra"], sysfs), flush=True)
    nota("sysfs size == setores da GPT (pos-expansao)",
         sysfs == dados["setores"])
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()
