#!/usr/bin/env python3
# Lacuna B, 2a passada: disco-inst (ja em 12 GiB) cresce para
# 16 GiB no host; UM boot; a particao e derivada do findmnt
# (sem blkid): /sys/class/block/<part>/size tem de ser IGUAL
# ao numero de setores da particao na GPT nova, no MESMO
# boot, e o df tem de mostrar o fs crescido.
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
    d0 = gpt(B)
    dados0 = [p for p in d0["primaria"]["particoes"]
              if p["nome"] == "PROPRIA_DADOS"][0]
    print("GPT antes: dados setores=%d integra=%s"
          % (dados0["setores"], d0["integra"]), flush=True)
    with open(B, "r+b") as f:
        f.truncate(16 * 1024 ** 3)
    print("disco crescido para 16 GiB (host)", flush=True)
    g = Guest([B], "lacb2")
    try:
        nota("boot unico apos o resize ate o shell",
             g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d = len(g.texto())
        g.enviar("S=$(findmnt -no SOURCE /opt/propria/dados); "
                 "echo SRC=$S; cat /sys/class/block/"
                 "$(basename $S)/size; df -m /opt/propria/dados "
                 "| tail -1; echo FIMB2")
        g.esperar("\nFIMB2", 60, d)
        seg = g.texto()[d:]
        print("SEG-B2:", seg[-600:].replace("\n", " | "),
              flush=True)
        import re
        m = re.search(r"\n(\d{6,})\s*\n", seg)
        sysfs = int(m.group(1)) if m else -1
        m2 = re.search(r"\n\S+\s+(\d+)\s+\d+\s+\d+\s+\d+%\s+"
                       r"/opt/propria/dados", seg)
        df_mb = int(m2.group(1)) if m2 else -1
        with open(os.path.join(BASE, "logs",
                               "transcript-lacuna-b2.txt"),
                  "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    d1 = gpt(B)
    dados1 = [p for p in d1["primaria"]["particoes"]
              if p["nome"] == "PROPRIA_DADOS"][0]
    print("GPT depois: dados setores=%d integra=%s sysfs=%d "
          "df=%d MiB" % (dados1["setores"], d1["integra"],
                         sysfs, df_mb), flush=True)
    nota("particao cresceu na GPT", dados1["setores"] >
         dados0["setores"])
    nota("sysfs size == GPT nova NO MESMO boot (BLKPG ok)",
         sysfs == dados1["setores"])
    nota("df mostra o fs crescido no mesmo boot",
         df_mb > 9000)
    nota("GPT integra apos expansao (host)", d1["integra"])
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()
