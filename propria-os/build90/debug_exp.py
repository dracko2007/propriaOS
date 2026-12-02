import socket, subprocess, threading, time, os
BASE = "/home/hatch/workspace/propria-os/build90"
SER = os.path.join(BASE, "ser-dbg.sock"); MON = os.path.join(BASE, "mon-dbg.sock")
for p in (SER, MON):
    if os.path.exists(p): os.unlink(p)
q = subprocess.Popen(["/home/hatch/workspace/tools/qemu", "-m", "2048",
    "-hda", os.path.join(BASE, "teste-expansao.img"), "-boot", "order=c",
    "-display", "none", "-serial", f"unix:{SER},server,nowait",
    "-monitor", f"unix:{MON},server,nowait", "-no-reboot"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
s = None
for _ in range(100):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(SER); s.settimeout(2); break
    except OSError: time.sleep(0.2)
buf = []; lock = threading.Lock()
def leitor():
    while True:
        try:
            b = s.recv(4096)
            if not b: break
            with lock: buf.append(b.decode("utf-8", "replace"))
        except (socket.timeout, TimeoutError): continue
        except OSError: break
threading.Thread(target=leitor, daemon=True).start()
def texto():
    with lock: return "".join(buf)
def esperar(t, to):
    ini = time.time()
    while time.time() - ini < to:
        if t in texto(): return True
        time.sleep(0.5)
    return False
def enviar(x): s.sendall((x + "\n").encode())
print("prompt:", esperar("propria> ", 700), flush=True)
enviar("sair"); print("root:", esperar("MODO TESTE", 60), flush=True)
antes = len(texto())
enviar("python3 /opt/propria/sistema/ota/expandir.py; echo; echo FIMDBG")
print("fimdbg:", esperar("\nFIMDBG", 120), flush=True)
print(texto()[antes:], flush=True)
antes = len(texto())
enviar("ls -la /opt/propria/dados/.sistema/ 2>&1; cat /sys/class/block/loop7/loop/offset 2>/dev/null; ls /sys/class/block/; echo; echo FIMDBG2")
esperar("\nFIMDBG2", 60)
print(texto()[antes:], flush=True)
enviar("poweroff")
time.sleep(25)
q.kill()
