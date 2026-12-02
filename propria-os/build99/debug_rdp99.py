#!/usr/bin/env python3
# Diagnostico Etapa 9: roda o xfreerdp MANUALMENTE no guest Terminal
# (saida direto no serial) para ver o erro real da conexao com o
# Server (10.99.0.2:3389), sem passar pela app de login.
import os, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99"
IMG = os.path.join(BASE, "teste-aceite99.img")
SER = os.path.join(BASE, "ser-dbg.sock")
MON = os.path.join(BASE, "mon-dbg.sock")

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
    print(texto()[antes:][-2500:], flush=True)
    return ok

print("boot...", flush=True)
esperar("MODO TESTE", 600)
time.sleep(15)
cmd("xfreerdp /version 2>&1 | head -2; ls -la /tmp/rdp.log 2>&1; ls -la /opt/propria/sistema/conectar.sh", "DBG1", 60)
cmd("nc -w 5 -v 10.99.0.2 3389 </dev/null 2>&1 | head -3; echo nc-fim", "DBG2", 90)
# xfreerdp manual com log DEBUG, em background com timeout de 90 s
antes = len(texto())
enviar("DISPLAY=:0 timeout 90 xfreerdp /v:10.99.0.2 /u:alice /p:senhaA123 /f /cert-ignore /log-level:INFO 2>&1 | head -40; echo DBG3FIM")
esperar("DBG3FIM", 240, antes)
print(texto()[antes:][-3000:], flush=True)
cmd("ps -eo args | grep '[x]freerdp' | head -2", "DBG4", 60)
enviar("poweroff")
ini = time.time()
while qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
vivo[0] = False
if qemu.poll() is None: qemu.kill()
print("debug fim", flush=True)
