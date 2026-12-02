import os, socket, subprocess, threading, time
BASE = "/home/hatch/workspace/propria-os/build103"
IMG = "/home/hatch/workspace/propria-os/build101/teste-a.img"
SER = os.path.join(BASE, "ser-sonda.sock")
MON = os.path.join(BASE, "mon-sonda.sock")
for p in (SER, MON):
    if os.path.exists(p): os.unlink(p)
q = subprocess.Popen(["/home/hatch/workspace/tools/qemu", "-m", "3072",
    "-drive", "file=%s,format=raw,if=ide,index=0" % IMG,
    "-boot", "order=c", "-display", "none", "-vga", "std",
    "-usb", "-device", "usb-tablet", "-no-reboot",
    "-serial", f"unix:{SER},server,nowait",
    "-monitor", f"unix:{MON},server,nowait",
    "-netdev", "user,id=n0", "-device", "e1000,netdev=n0"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
s = None
for _ in range(100):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(SER); s.settimeout(2); break
    except OSError: time.sleep(0.2)
f = open(os.path.join(BASE, "logs", "sonda-a.txt"), "wb")
ini = time.time()
while time.time() - ini < 600:
    try:
        b = s.recv(4096)
        if b: f.write(b); f.flush()
    except (socket.timeout, TimeoutError): pass
    if q.poll() is not None: break
f.close()
print("qemu vivo:", q.poll() is None, flush=True)
# deixa o QEMU vivo para inspecao; o script termina mas o filho fica
