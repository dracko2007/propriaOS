#!/usr/bin/env python3
# Lacuna E (C3, dois discos): boot LIVE pelo pendrive
# (boot913t.img = sda) com o disco INTERNO ja instalado
# (disco-inst.img = sdb, PROPRIA_DADOS com o arquivo-marca
# MARCA-INTERNO.txt gravado pelo host via debugfs). O
# /opt/propria/dados montado tem de ser o do PENDRIVE (loop
# sobre /dev/sda), NAO o do disco interno: a marca NAO pode
# aparecer e o backing_file do loop aponta para /dev/sda.
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness110 import Guest, nota, resultados

BASE = "/home/hatch/workspace/propria-os/build110"
PENDRIVE = os.path.join(BASE, "boot913t.img")
INTERNO = os.path.join(BASE, "disco-inst.img")


def part_offset(img, rotulo):
    r = subprocess.run(["python3", os.path.join(
        BASE, "scripts", "gptcheck.py"), img],
        capture_output=True, text=True)
    d = json.loads(r.stdout)
    for p in d["primaria"]["particoes"]:
        if p["nome"] == rotulo:
            return p["first"] * 512, p["setores"] * 512
    raise RuntimeError("particao nao achada: " + rotulo)


def plantar_marca():
    off, size = part_offset(INTERNO, "PROPRIA_DADOS")
    part = os.path.join(BASE, "scratch", "interno-dados.img")
    os.makedirs(os.path.dirname(part), exist_ok=True)
    subprocess.run(["dd", "if=%s" % INTERNO, "of=%s" % part,
                    "bs=1M", "skip=%d" % (off // 1048576),
                    "count=%d" % (size // 1048576),
                    "status=none"], check=True)
    with open(os.path.join(BASE, "scratch", "marca.txt"),
              "w") as f:
        f.write("MARCA-INTERNO-LACUNA-E\n")
    subprocess.run(["debugfs", "-w", "-R",
                    "write %s /MARCA-INTERNO.txt"
                    % os.path.join(BASE, "scratch", "marca.txt"),
                    part], check=True, capture_output=True)
    subprocess.run(["dd", "if=%s" % part, "of=%s" % INTERNO,
                    "bs=1M", "seek=%d" % (off // 1048576),
                    "conv=notrunc", "status=none"], check=True)
    r = subprocess.run(["debugfs", "-R", "ls /", part],
                       capture_output=True, text=True)
    ok = "MARCA-INTERNO" in r.stdout
    os.remove(part)
    print("marca plantada no disco interno:", ok, flush=True)
    return ok


def main():
    nota("marca plantada na PROPRIA_DADOS do disco interno",
         plantar_marca())
    g = Guest([PENDRIVE, INTERNO], "lace")
    try:
        nota("boot live pelo pendrive (sda) ate o shell",
             g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d = len(g.texto())
        g.enviar("grep ' /opt/propria/dados ' /proc/mounts; "
                 "ls /opt/propria/dados/MARCA-INTERNO.txt "
                 "2>&1; losetup -a 2>/dev/null | head -3; "
                 "cat /sys/class/block/loop0/loop/backing_file "
                 "2>/dev/null; blkid | grep PROPRIA_DADOS; "
                 "echo FIME")
        g.esperar("\nFIME", 60, d)
        seg = g.texto()[d:]
        print("SEG-E:", seg[-1000:].replace("\n", " | "),
              flush=True)
        nota("dados montado (findmnt responde)",
             "/dev/loop" in seg or "/dev/sda" in seg)
        nota("MARCA do disco interno NAO aparece (montou o "
             "do pendrive)", "MARCA-INTERNO.txt" in seg and
             ("No such file" in seg or "nao existe" in
              seg.lower() or "can't" in seg.lower() or
              "cannot" in seg.lower()))
        nota("loop ancorado em /dev/sda (pendrive)",
             "/dev/sda" in seg)
        with open(os.path.join(BASE, "logs",
                               "transcript-lacuna-e.txt"),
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
