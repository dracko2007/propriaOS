import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness111 import Guest
nome = sys.argv[1]
B = "/home/hatch/workspace/propria-os/build111/disco-b111.img"
g = Guest([B], nome)
ok = g.esperar("propria> ", 900)
print("BOOT %s: %s" % (nome, ok), flush=True)
with open("/home/hatch/workspace/propria-os/build111/logs/transcript-%s.txt" % nome, "w") as f:
    f.write(g.texto())
time.sleep(1500)
print("estacionamento encerrado", flush=True)
