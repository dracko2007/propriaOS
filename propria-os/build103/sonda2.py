#!/usr/bin/env python3
# Sonda 2: boota uma COPIA do teste-a.img (build101) e, se o shell
# de teste aparecer no serial, despeja o estado (componentes,
# .sistema, rede.conf) via root MODO TESTE e desliga limpo.
import os, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build103"
ORIG = "/home/hatch/workspace/propria-os/build101/teste-a.img"
IMG = os.path.join(BASE, "teste-a-copia.img")
SER = os.path.join(BASE, "ser-sonda.sock")
MON = os.path.join(BASE, "mon-sonda.sock")

if not os.path.exists(IMG):
    shutil.copyfile(ORIG, IMG)

for p in (SER, MON):
    if os.path.exists(p): os.unlink(p)
qemu = subprocess.Popen([
    "/home/hatch/workspace/tools/qemu", "-m", "3072",
    "-drive", "file=%s,format=raw,if=ide,index=0" % IMG,
    "-boot", "order=c", "-display", "none", "-vga", "std",
    "-usb", "-device", "usb-tablet", "-no-reboot",
    "-serial", f"unix:{SER},server,nowait",
    "-monitor", f"unix:{MON},server,nowait",
    "-netdev", "user,id=n0", "-device", "e1000,netdev=n0",
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

sock = None
for _ in range(100):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(SER); s.settimeout(2); sock = s; break
    except OSError: time.sleep(0.2)
if sock is None: raise RuntimeError("serial nao conectou")

buf = []; lock = threading.Lock(); vivo = [True]
logf = open(os.path.join(BASE, "logs", "sonda-a.txt"), "ab")
def leitor():
    while vivo[0]:
        try:
            b = sock.recv(4096)
            if not b: break
            logf.write(b); logf.flush()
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

def enviar(s):
    try: sock.sendall((s + "\n").encode())
    except OSError: pass

def root_cmd(cmd, marcador, timeout=120):
    antes = len(texto())
    enviar(cmd + "; echo; echo " + marcador)
    ok = esperar("\n" + marcador, timeout, antes)
    return ok, texto()[antes:]

print("esperando o shell (ate 1500s)...", flush=True)
ok = esperar("propria> ", 1500)
print("SHELL:", ok, flush=True)
with open(os.path.join(BASE, "logs", "sonda-a-resultado.txt"), "w") as f:
    f.write("shell=%s\n" % ok)
if ok:
    enviar("sair")
    okroot = esperar("MODO TESTE", 120)
    print("ROOT:", okroot, flush=True)
    if okroot:
        okc, seg = root_cmd(
            "echo ===VERSOES; for c in motor shell desktop servicos apps; do "
            "printf '%s=' $c; cat /opt/propria/dados/.sistema/componentes/$c/versao.txt "
            "2>/dev/null || echo '(sem)'; done; "
            "echo ===SISTEMA; ls /opt/propria/dados/.sistema/; "
            "echo ===MANIFESTOS; ls /opt/propria/dados/.sistema/manifestos/ 2>/dev/null; "
            "cat /opt/propria/dados/.sistema/manifestos/indice.txt 2>/dev/null; "
            "echo ===REDECONF; ls -l /opt/propria/dados/.config/ 2>/dev/null; "
            "echo ===MIDIA; ls /opt/propria/dados/midia/; echo FIMESTADO", "FIMESTADO2", 180)
        with open(os.path.join(BASE, "logs", "estado-testea.txt"), "w") as f:
            f.write(seg)
        print("ESTADO gravado, okc=", okc, flush=True)
    enviar("poweroff")
    ini = time.time()
    while qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
vivo[0] = False
if qemu.poll() is None: qemu.kill()
print("FIM SONDA2, qemu rc=", qemu.poll(), flush=True)
