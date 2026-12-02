#!/usr/bin/env python3
# Diagnostico Etapa 9 (rodada 3): fluxo EXATO da app com sh -x no
# serial + screenshot no meio da tentativa.
import os, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99"
IMG = os.path.join(BASE, "teste-aceite99.img")
SER = os.path.join(BASE, "ser-dbg3.sock")
MON = os.path.join(BASE, "mon-dbg3.sock")

for pth in (SER, MON):
    if os.path.exists(pth): os.unlink(pth)
qemu = subprocess.Popen([
    "/home/hatch/workspace/tools/qemu", "-m", "1024", "-smp", "1",
    "-hda", IMG, "-boot", "order=c", "-display", "none",
    "-serial", f"unix:{SER},server,nowait",
    "-monitor", f"unix:{MON},server,nowait",
    "-netdev", "socket,id=n0,connect=127.0.0.1:12399",
    "-device", "e1000,netdev=n0", "-no-reboot",
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
sock = None
for _ in range(100):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(SER); s.settimeout(2); sock = s; break
    except OSError: time.sleep(0.2)
buf = []; lock = threading.Lock(); vivo = [True]
def leitor():
    while vivo[0]:
        try:
            b = sock.recv(4096)
            if not b: break
            with lock: buf.append(b.decode("utf-8", "replace"))
        except (socket.timeout, TimeoutError): continue
        except OSError: break
threading.Thread(target=leitor, daemon=True).start()
def texto():
    with lock: return "".join(buf)
def esperar(trecho, timeout, desde=0):
    ini = time.time()
    while time.time() - ini < timeout:
        if trecho in texto()[desde:]: return True
        if qemu.poll() is not None: return False
        time.sleep(0.5)
    return False
def enviar(s): sock.sendall((s + "\n").encode())
def monitor(cmd):
    try:
        m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        m.connect(MON); m.settimeout(5); m.recv(4096)
        m.sendall((cmd + "\n").encode()); time.sleep(1); m.close()
    except OSError: pass
def shot(nome):
    ppm = os.path.join(BASE, nome + ".ppm"); png = os.path.join(BASE, nome + ".png")
    monitor("screendump " + ppm); time.sleep(2)
    subprocess.run(["python3", "/home/hatch/workspace/propria-os/build89/ppm2png.py", ppm, png],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

print("boot...", flush=True)
esperar("MODO TESTE", 600)
time.sleep(20)
antes = len(texto())
enviar("printf 'senhaA123' > /opt/propria/terminal-pass.tmp; chmod 600 /opt/propria/terminal-pass.tmp; "
       "date +%s; DISPLAY=:0 sh -x /opt/propria/sistema/conectar.sh 10.99.0.2 alice; echo CODCON=$?; "
       "date +%s; ls -la /tmp/rdp.log; cat /tmp/rdp.log; echo DBGCFIM")
# no meio da tentativa (se conectar, xfreerdp fica rodando)
time.sleep(75)
shot("dbg3-meio")
ok = esperar("DBGCFIM", 420, antes)
print("conectar.sh retornou:", ok, flush=True)
print(texto()[antes:][-3500:], flush=True)
shot("dbg3-fim")
enviar("poweroff")
ini = time.time()
while qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
vivo[0] = False
if qemu.poll() is None: qemu.kill()
print("debug3 fim", flush=True)
