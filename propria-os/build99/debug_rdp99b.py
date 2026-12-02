#!/usr/bin/env python3
# Diagnostico Etapa 9 (rodada 2): (a) fluxo EXATO do conectar.sh
# cronometrado; (b) xfreerdp com /log-level:DEBUG gravando em
# arquivo (sem pipe), timeout 45; (c) idem com /sec:rdp.
import os, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99"
IMG = os.path.join(BASE, "teste-aceite99.img")
SER = os.path.join(BASE, "ser-dbg2.sock")
MON = os.path.join(BASE, "mon-dbg2.sock")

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
def cmd(c, marcador, timeout=120, mostra=2500):
    antes = len(texto())
    enviar(c + "; echo; echo " + marcador)
    ok = esperar("\n" + marcador, timeout, antes)
    print("### %s ok=%s" % (marcador, ok), flush=True)
    print(texto()[antes:][-mostra:], flush=True)
    return ok

print("boot...", flush=True)
esperar("MODO TESTE", 600)
time.sleep(15)
# (a) fluxo exato da app
cmd("printf 'senhaA123' > /opt/propria/terminal-pass.tmp; chmod 600 /opt/propria/terminal-pass.tmp; "
    "time DISPLAY=:0 /opt/propria/sistema/conectar.sh 10.99.0.2 alice; echo CODCON=$?; ls -la /tmp/rdp.log; head -20 /tmp/rdp.log",
    "DBGA", 300, 3000)
# (b) DEBUG em arquivo, flags do conectar.sh
cmd("DISPLAY=:0 timeout 45 xfreerdp /v:10.99.0.2 /u:alice /p:senhaA123 /f /cert-ignore "
    "/dynamic-resolution /network:lan /log-level:DEBUG > /tmp/dbg-b.log 2>&1; echo CODB=$?; wc -l /tmp/dbg-b.log; tail -25 /tmp/dbg-b.log",
    "DBGB", 180, 3500)
# (c) /sec:rdp
cmd("DISPLAY=:0 timeout 45 xfreerdp /v:10.99.0.2 /u:alice /p:senhaA123 /f /cert-ignore "
    "/sec:rdp /log-level:DEBUG > /tmp/dbg-c.log 2>&1; echo CODC=$?; tail -15 /tmp/dbg-c.log",
    "DBGC", 180, 3000)
enviar("poweroff")
ini = time.time()
while qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
vivo[0] = False
if qemu.poll() is None: qemu.kill()
print("debug2 fim", flush=True)
