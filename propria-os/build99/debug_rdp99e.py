#!/usr/bin/env python3
# Diagnostico Etapa 9 (rodada 5): wrapper v2 - roda o conectar.sh
# real capturando stdout/exit, despeja env completo e o rdp.log.
import os, re, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99"
IMG = os.path.join(BASE, "teste-aceite99.img")
SER = os.path.join(BASE, "ser-dbg5.sock")
MON = os.path.join(BASE, "mon-dbg5.sock")
XDO = "DISPLAY=:0 xdotool"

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
def cmd(c, marcador, timeout=120):
    antes = len(texto())
    enviar(c + "; echo; echo " + marcador)
    ok = esperar("\n" + marcador, timeout, antes)
    return ok, texto()[antes:]

print("boot...", flush=True)
esperar("MODO TESTE", 600)
time.sleep(20)
cmd("cp /opt/propria/sistema/conectar.sh /tmp/conectar-real.sh", "V0", 60)
linhas = [
    "#!/bin/sh",
    "{ echo INICIO; env; } >> /tmp/app-debug.log 2>&1",
    "/tmp/conectar-real.sh \"$@\" > /tmp/app-saida.log 2>&1",
    "echo \"EXIT-REAL:$?\" >> /tmp/app-debug.log",
    "cat /tmp/app-saida.log >> /tmp/app-debug.log 2>&1",
    "{ echo RDPLOG:; ls -la /tmp/rdp.log; cat /tmp/rdp.log; } >> /tmp/app-debug.log 2>&1",
    "echo RDPFIM:99",
]
printf_arg = " ".join("'%s'" % l.replace("'", "'\\''") for l in linhas)
cmd("printf '%s\\n' " + printf_arg + " > /opt/propria/sistema/conectar.sh; "
    "chmod +x /opt/propria/sistema/conectar.sh; cat /opt/propria/sistema/conectar.sh", "V1", 60)
ok, seg = cmd("cat /opt/propria/sistema/conectar.sh", "V2", 60)
print("wrapper v2:", seg[-700:], flush=True)
cmd(XDO + " search --name 'Propria OS Terminal' windowactivate --sync "
          "getwindowgeometry --shell", "GEO5", 90)
_, seg = cmd("true", "GEO5B", 30)
mm = re.findall(r"X=(\d+)\s+Y=(\d+)", seg)
cx, cy = (int(mm[-1][0]), int(mm[-1][1])) if mm else (410, 185)
cmd(XDO + " mousemove %d %d click 1 type 'alice'" % (cx + 230, cy + 194), "G1", 60)
cmd(XDO + " mousemove %d %d click 1 type 'senhaA123'" % (cx + 230, cy + 266), "G2", 60)
cmd(XDO + " mousemove %d %d click 1" % (cx + 45, cy + 363), "G3", 60)
print("conectar clicado; esperando 90 s...", flush=True)
time.sleep(90)
ok, seg = cmd("cat /tmp/app-debug.log", "DBG5FIM", 120)
print(seg[-4000:], flush=True)
enviar("poweroff")
ini = time.time()
while qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
vivo[0] = False
if qemu.poll() is None: qemu.kill()
print("debug5 fim", flush=True)
