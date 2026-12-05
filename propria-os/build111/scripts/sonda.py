import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness111 import Guest
B = "/home/hatch/workspace/propria-os/build111/disco-b111.img"
g = Guest([B], "sonda")
try:
    ok = g.esperar("propria> ", 900)
    print("BOOT:", ok, flush=True)
    d0 = len(g.texto())
    g.enviar("sair")
    t = 0
    while t < 240:
        time.sleep(10); t += 10
        s = g.texto()[d0:]
        if "MODO TESTE" in s:
            print("MODO TESTE apareceu em ~%ds" % t, flush=True)
            break
        if s.count("propria> ") >= 1 and "Ate logo" in s:
            print("shell REINICIOU (sem MODO TESTE) em ~%ds" % t, flush=True)
            break
    else:
        print("nem MODO TESTE nem reinicio em 240s", flush=True)
    print("CAUDA:", g.texto()[d0:][-600:].replace("\n", " | "), flush=True)
    with open("/home/hatch/workspace/propria-os/build111/logs/transcript-sonda.txt", "w") as f:
        f.write(g.texto())
finally:
    g.desligar()
