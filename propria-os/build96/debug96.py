import os, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build96"
IMG = os.path.join(BASE, "teste-ota96.img")
SER = os.path.join(BASE, "ser-dbg.sock")
MON = os.path.join(BASE, "mon-dbg.sock")

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "2048",
            "-hda", IMG, "-hdb", os.path.join(BASE, "backup-disco.img"),
            "-boot", "order=c", "-display", "none",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0", "-device", "e1000,netdev=n0",
            "-no-reboot",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None
        for _ in range(100):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SER); s.settimeout(2); self.sock = s; break
            except OSError: time.sleep(0.2)
        self.buf = []; self.lock = threading.Lock(); self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()
    def _leitor(self):
        while self.vivo:
            try:
                b = self.sock.recv(4096)
                if not b: break
                with self.lock: self.buf.append(b.decode("utf-8", "replace"))
            except (socket.timeout, TimeoutError): continue
            except OSError: break
    def texto(self):
        with self.lock: return "".join(self.buf)
    def esperar(self, trecho, timeout):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto(): return True
            if self.qemu.poll() is not None: return False
            time.sleep(0.5)
        return False
    def esperar_delta(self, trecho, timeout, desde):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto()[desde:]: return True
            if self.qemu.poll() is not None: return False
            time.sleep(0.5)
        return False
    def enviar(self, s): self.sock.sendall((s + "\n").encode())
    def desligar(self):
        try: self.enviar("poweroff")
        except OSError: pass
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 90: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()

def root_cmd(g, cmd, marcador, timeout=90):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:]

g = Guest()
try:
    print("shell:", g.esperar("propria> ", 600), flush=True)
    g.enviar("sair")
    print("root:", g.esperar("MODO TESTE", 60), flush=True)
    ok, seg = root_cmd(g, "ls -la /opt/propria/dados/ | head; ls -l /etc/local.d/; echo FIMA", "FIMA2", 60)
    print(seg[-1500:], flush=True)
    ok, seg = root_cmd(g, "ps w | grep -E 'publicar|backup.py' | grep -v grep; echo FIMB", "FIMB2", 60)
    print(seg[-800:], flush=True)
    ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/publicar-loop.log 2>/dev/null | head -20; cat /opt/propria/dados/.sistema/publicar.log 2>/dev/null | head; ls -la /opt/propria/dados/.sistema/; echo FIMC", "FIMC2", 60)
    print(seg[-1500:], flush=True)
    ok, seg = root_cmd(g, "sh -x /etc/local.d/97-publicar.start; ls -ld /opt/propria/dados/publicar; echo FIMD", "FIMD2", 60)
    print(seg[-1200:], flush=True)
    ok, seg = root_cmd(g, "tail -5 /opt/propria/dados/.sistema/ota.log; ls /opt/propria/dados/.sistema/manifestos/ 2>/dev/null; echo FIME", "FIME2", 60)
    print(seg[-800:], flush=True)
finally:
    g.desligar()
print("FIM-DEBUG", flush=True)
