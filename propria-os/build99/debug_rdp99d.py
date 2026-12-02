#!/usr/bin/env python3
# Diagnostico Etapa 9 (rodada 4): intercepta o conectar.sh com um
# wrapper que registra args, PWD, env e o estado do terminal-pass
# .tmp no instante em que a APP chama - depois executa o real.
import os, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99"
IMG = os.path.join(BASE, "teste-aceite99.img")
SER = os.path.join(BASE, "ser-dbg4.sock")
MON = os.path.join(BASE, "mon-dbg4.sock")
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
def monitor(cm):
    try:
        m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        m.connect(MON); m.settimeout(5); m.recv(4096)
        m.sendall((cm + "\n").encode()); time.sleep(1); m.close()
    except OSError: pass
def shot(nome):
    ppm = os.path.join(BASE, nome + ".ppm"); png = os.path.join(BASE, nome + ".png")
    monitor("screendump " + ppm); time.sleep(2)
    subprocess.run(["python3", "/home/hatch/workspace/propria-os/build89/ppm2png.py", ppm, png],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

print("boot...", flush=True)
esperar("MODO TESTE", 600)
time.sleep(20)
# instala o wrapper (rootfs em RAM - nao toca a imagem)
cmd("cp /opt/propria/sistema/conectar.sh /tmp/conectar-real.sh", "W0", 60)
cmd("printf '%s\\n' '#!/bin/sh' "
    "'{ echo \"ARGS:[$1][$2]\"; echo \"PWD:$PWD\"; echo \"DISPLAY=[$DISPLAY]\"; "
    "ls -la /opt/propria/terminal-pass.tmp; od -c /opt/propria/terminal-pass.tmp | head -2; } "
    ">> /tmp/app-debug.log 2>&1' "
    "'exec /tmp/conectar-real.sh \"$@\"' > /opt/propria/sistema/conectar.sh; "
    "chmod +x /opt/propria/sistema/conectar.sh; cat /opt/propria/sistema/conectar.sh", "W1", 60)
ok, seg = cmd("cat /opt/propria/sistema/conectar.sh", "W2", 60)
print("wrapper:", seg[-600:], flush=True)
# preenche o formulario como os drivers de aceite
cmd(XDO + " search --name 'Propria OS Terminal' windowactivate --sync "
          "getwindowgeometry --shell", "GEO4", 90)
_, seg = cmd("true", "GEO4B", 30)
import re
mm = re.findall(r"X=(\d+)\s+Y=(\d+)", seg)
cx, cy = (int(mm[-1][0]), int(mm[-1][1])) if mm else (410, 185)
print("janela em", cx, cy, flush=True)
cmd(XDO + " mousemove %d %d click 1 type 'alice'" % (cx + 230, cy + 194), "F1", 60)
cmd(XDO + " mousemove %d %d click 1 type 'senhaA123'" % (cx + 230, cy + 266), "F2", 60)
cmd(XDO + " mousemove %d %d click 1" % (cx + 45, cy + 363), "F3", 60)
print("conectar clicado; esperando 100 s...", flush=True)
time.sleep(100)
shot("dbg4-tela")
ok, seg = cmd("cat /tmp/app-debug.log; echo ---; cat /tmp/rdp.log; echo ---; ps -eo args | grep '[x]freerdp' | head -2", "DBG4FIM", 120)
print(seg[-3000:], flush=True)
enviar("poweroff")
ini = time.time()
while qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
vivo[0] = False
if qemu.poll() is None: qemu.kill()
print("debug4 fim", flush=True)
