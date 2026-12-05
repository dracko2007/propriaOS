#!/usr/bin/env python3
# Lacuna B (BLKPG 0x1269, modo DIRETO): o disco instalado
# (disco-inst.img, 8 GiB) e crescido no HOST para 12 GiB. Um
# UNICO boot: /sys/class/block/<part>/size da PROPRIA_DADOS tem
# de refletir o tamanho NOVO ja nesse boot (com o BLKPG errado
# da 9.1.2 o ioctl voltava ENOTTY e o size so subiria apos um
# segundo boot) e o df mostra o fs crescido. No fim, GPT do
# host integra (primaria+backup no fim novo do disco).
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness110 import Guest, nota, resultados

BASE = "/home/hatch/workspace/propria-os/build110"
B = os.path.join(BASE, "disco-inst.img")


def gpt_dados(img):
    r = subprocess.run(["python3", os.path.join(
        BASE, "scripts", "gptcheck.py"), img],
        capture_output=True, text=True)
    d = json.loads(r.stdout)
    for p in d["primaria"]["particoes"]:
        if p["nome"] == "PROPRIA_DADOS":
            return d, p
    return d, None


def main():
    d0, dados0 = gpt_dados(B)
    print("GPT antes: dados=%s integra=%s"
          % (dados0, d0["integra"]), flush=True)
    nota("GPT integra antes do resize", d0["integra"])
    with open(B, "r+b") as f:
        f.truncate(12 * 1024 ** 3)
    print("disco crescido para 12 GiB (host)", flush=True)
    g = Guest([B], "lacb")
    try:
        nota("boot unico apos o resize ate o shell",
             g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d = len(g.texto())
        g.enviar("P=$(blkid -L PROPRIA_DADOS); echo PART=$P; "
                 "cat /sys/class/block/$(basename $P)/size; "
                 "df -m /opt/propria/dados | tail -1; "
                 "grep -i 'expans' /var/log/messages 2>/dev/null "
                 "| tail -3; echo FIMB")
        g.esperar("\nFIMB", 60, d)
        seg = g.texto()[d:]
        print("SEG-B:", seg[-900:].replace("\n", " | "), flush=True)
        import re
        m = re.search(r"PART=/dev/(sd[a-z]\d+)", seg)
        part = m.group(1) if m else None
        nota("particao de dados identificada", part is not None)
        # tamanho esperado: GPT nova (host) apos o boot
        d1, dados1 = gpt_dados(B)
        esp = dados1["setores"] if dados1 else -1
        m2 = re.search(r"\n(\d{6,})\n", seg)
        size_sys = int(m2.group(1)) if m2 else -1
        print("size sysfs=%d esperado(GPT)=%d" % (size_sys, esp),
              flush=True)
        nota("sysfs size == GPT nova NO MESMO boot (BLKPG ok)",
             size_sys == esp and esp > dados0["setores"])
        m3 = re.search(r"\n\S+\s+(\d+)\s+\d+\s+\d+\s+\d+%\s+"
                       r"/opt/propria/dados", seg)
        total_mb = int(m3.group(1)) if m3 else -1
        esp_mb = esp * 512 // 1048576
        print("df total=%d MiB esperado~%d MiB" % (total_mb, esp_mb),
              flush=True)
        nota("df mostra o fs crescido (resize2fs no mesmo boot)",
             total_mb > 0 and abs(total_mb - esp_mb) < 300)
        nota("GPT integra apos expansao (host)",
             d1["integra"])
        with open(os.path.join(BASE, "logs",
                               "transcript-lacuna-b.txt"),
                  "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()
