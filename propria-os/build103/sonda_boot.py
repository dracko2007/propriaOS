import os, socket, subprocess, threading, time
BASE = "/home/hatch/workspace/propria-os/build103"
IMG = os.path.join(BASE, "teste-103.img")
SER = os.path.join(BASE, "ser-sonda.sock")
for p in (SER,):
    if os.path.exists(p): os.unlink(p)
q = subprocess.Popen(["/home/hatch/workspace/tools/qemu", "-m", "4096",
    "-hda", IMG, "-boot", "order=c", "-display", "none", "-vga", "std",
    "-serial", f"unix:{SER},server,nowait",
    "-netdev", "user,id=n0", "-device", "e1000,netdev=n0"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
s = None
for _ in range(100):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(SER); s.settimeout(2); break
    except OSError: time.sleep(0.2)
f = open(os.path.join(BASE, "logs", "sonda-boot.txt"), "wb")
ini = time.time()
while time.time() - ini < 300:
    try:
        b = s.recv(4096)
        if b: f.write(b); f.flush()
    except (socket.timeout, TimeoutError): pass
    if q.poll() is not None: break
f.close()
print("qemu vivo:", q.poll() is None)
