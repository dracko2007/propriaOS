#!/usr/bin/env python3
# Lacuna C (C1-B, caminho loop): a combinada de teste
# (boot913t.img, layout de 3072 MiB) e TRUNCADA para 6144 MiB
# - o "disco maior que a imagem". O boot tem de expandir a
# PROPRIA_DADOS via loop ate encostar na GPT de backup
# realocada. Provas: df no guest com o espaco novo; registro de
# versoes dos componentes no live; GPT (host) primaria E de
# backup integras, backup no ultimo LBA dos 6 GiB.
# ATENCAO: esta e a ULTIMA prova a usar o boot913t (ele e
# truncado no processo).
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness110 import Guest, nota, resultados

BASE = "/home/hatch/workspace/propria-os/build110"
C = os.path.join(BASE, "boot913t.img")


def gpt(img):
    r = subprocess.run(["python3", os.path.join(
        BASE, "scripts", "gptcheck.py"), img],
        capture_output=True, text=True)
    return json.loads(r.stdout)


def main():
    d0 = gpt(C)
    dados0 = [p for p in d0["primaria"]["particoes"]
              if p["nome"] == "PROPRIA_DADOS"][0]
    print("GPT antes (layout 3072): dados last=%d backup=%d"
          % (dados0["last"], d0["primaria"]["backup_lba"]),
          flush=True)
    subprocess.run(["truncate", "-s", "6144M", C], check=True)
    print("disco truncado para 6144 MiB (host)", flush=True)
    g = Guest([C], "lacc")
    try:
        nota("boot da combinada em disco maior ate o shell",
             g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 60))
        time.sleep(2)
        d = len(g.texto())
        g.enviar("for c in motor desktop apps shell servicos; "
                 "do printf '%s=' $c; cat "
                 "/opt/propria/componentes/$c/versao.txt; done; "
                 "echo FIMVERC")
        g.esperar("\nFIMVERC", 30, d)
        segv = g.texto()[d:]
        for esp in ("motor=9.6", "desktop=9.4.1", "apps=9.3.6",
                    "shell=9.5.7", "servicos=9.4.6"):
            nota("registro no live: " + esp, esp in segv)
        d = len(g.texto())
        g.enviar("df -m /opt/propria/dados | tail -1; "
                 "grep ' /opt/propria/dados ' /proc/mounts; "
                 "which sgdisk gdisk parted; echo FIMC")
        g.esperar("\nFIMC", 60, d)
        seg = g.texto()[d:]
        print("SEG-C:", seg[-700:].replace("\n", " | "),
              flush=True)
        import re
        m = re.search(r"\n\S+\s+(\d+)\s+\d+\s+\d+\s+\d+%\s+"
                      r"/opt/propria/dados", seg)
        total_mb = int(m.group(1)) if m else -1
        nota("dados montado via loop", "/dev/loop" in seg)
        # esperado: 6144 - inicio dos dados (1169) - GPT backup
        # (~16 MiB) ~= 4959 MiB
        nota("df mostra o espaco novo (~4,9 GiB)",
             4500 < total_mb < 5100)
        with open(os.path.join(BASE, "logs",
                               "transcript-lacuna-c.txt"),
                  "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    d1 = gpt(C)
    dados1 = [p for p in d1["primaria"]["particoes"]
              if p["nome"] == "PROPRIA_DADOS"][0]
    print("GPT depois: integra=%s dados last=%d backup_lba=%d "
          "total=%d" % (d1["integra"], dados1["last"],
                        d1["primaria"]["backup_lba"],
                        d1["total_setores"]), flush=True)
    nota("GPT primaria+backup integras apos expansao",
         d1["integra"])
    nota("GPT de backup no ultimo LBA do disco maior",
         d1["backup_no_ultimo_lba"])
    nota("particao de dados cresceu ate encostar no backup",
         dados1["last"] > dados0["last"] and
         dados1["last"] == d1["primaria"]["arr_lba"] - 1)
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()
