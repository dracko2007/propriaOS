import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("RAM_TESTE", "4096")
from harness113sb import Guest

B = "/home/hatch/workspace/propria-os/build113"
g = Guest([os.path.join(B, "live912.img")], "sonda")
try:
    for i in range(12):
        time.sleep(30)
        ppm = os.path.join(B, "logs", "sonda.ppm")
        g.screendump(ppm)
        subprocess.run(["python3",
                        "/home/hatch/workspace/propria-os/build111"
                        "/scripts/ppm2png.py", ppm,
                        os.path.join(B, "logs",
                                     "sonda-%03d.png" % ((i + 1) * 30))],
                       capture_output=True)
        print("t=%ds serial-tail: %r" % ((i + 1) * 30,
                                         g.texto()[-160:]),
              flush=True)
        if "propria> " in g.texto():
            print("SHELL APARECEU", flush=True)
            break
finally:
    g.desligar()
