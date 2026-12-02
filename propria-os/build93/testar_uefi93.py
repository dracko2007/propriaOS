#!/usr/bin/env python3
# Tentativa de boot UEFI (OVMF) do disco C instalado (firmware=ambos)
import os
import socket
import subprocess
import sys
import threading
import time

BASE = "/home/hatch/workspace/propria-os/build93"
C = os.path.join(BASE, "teste-c.img")
SER = os.path.join(BASE, "ser-uefi.sock")
for p in (SER,):
    if os.path.exists(p):
        os.unlink(p)
subprocess.run(["cp", "/usr/share/OVMF/OVMF_VARS_4M.fd",
                os.path.join(BASE, "scratch/vars.fd")], check=True)
cmd = ["/home/hatch/workspace/tools/qemu", "-m", "2048",
       "-display", "none", "-vga", "std",
       "-drive", "if=pflash,format=raw,unit=0,readonly=on,"
       "file=/usr/share/OVMF/OVMF_CODE_4M.fd",
       "-drive", "if=pflash,format=raw,unit=1,file=" +
       os.path.join(BASE, "scratch/vars.fd"),
       "-serial", "unix:%s,server,nowait" % SER,
       "-no-reboot",
       "-drive", "file=%s,format=raw,if=ide,index=0" % C,
       "-boot", "order=c"]
q = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL)
sock = None
for _ in range(100):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(SER)
        s.settimeout(2)
        sock = s
        break
    except OSError:
        time.sleep(0.2)
buf = []
lock = threading.Lock()


def leitor():
    while True:
        try:
            b = sock.recv(4096)
            if not b:
                break
            with lock:
                buf.append(b.decode("utf-8", "replace"))
        except (socket.timeout, TimeoutError):
            continue
        except OSError:
            break


threading.Thread(target=leitor, daemon=True).start()
ini = time.time()
ok = False
while time.time() - ini < 600:
    with lock:
        t = "".join(buf)
    if "propria> " in t:
        ok = True
        break
    if q.poll() is not None:
        break
    time.sleep(1)
print("UEFI-BOOT:", "OK propria>" if ok else "NAO CHEGOU", flush=True)
with lock:
    texto = "".join(buf)
with open(os.path.join(BASE, "logs-uefi.txt"), "w") as f:
    f.write(texto)
print("SERIAL-TAIL:", texto[-800:], flush=True)
try:
    sock.sendall(b"poweroff\n")
except OSError:
    pass
time.sleep(5)
if q.poll() is None:
    q.kill()
