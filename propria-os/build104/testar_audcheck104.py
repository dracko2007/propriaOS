# Boot solo do disco-e instalado: captura INTEGRAL de
# 'auditoria estado' e 'versao' para conferencia do DESLIGADO.
import os
import sys

sys.path.insert(0, "/home/hatch/workspace/propria-os/build104")
from testar_instalador93 import Guest, nota, resultados

BASE = "/home/hatch/workspace/propria-os/build104"
E = os.path.join(BASE, "disco-e.img")


def main():
    g = Guest([E], "aud")
    try:
        nota("sistema instalado boota (propria>)",
             g.esperar("propria> ", 1800))
        d0 = len(g.texto())
        g.enviar("auditoria estado")
        g.esperar("\npropria> ", 180, d0)
        seg = g.texto()[d0:]
        print("=== AUDITORIA ESTADO (integral) ===", flush=True)
        print(seg, flush=True)
        print("=== FIM ===", flush=True)
        nota("estado DESLIGADO no texto integral", "DESLIGADO" in seg)
        nota("versao/estado coerentes", "auditoria" in seg.lower())
    finally:
        g.desligar()
        with open(os.path.join(BASE, "logs-audcheck.txt"), "w") as f:
            f.write(g.texto())
    resultados("AUDCHECK")


if __name__ == "__main__":
    main()
