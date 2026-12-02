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

COMP = "/opt/propria/dados/.sistema/componentes/servicos/etc/local.d"
g = Guest()
try:
    print("FASE1 shell:", g.esperar("propria> ", 600), flush=True)
    g.enviar("sair"); g.esperar("MODO TESTE", 60)
    planta = (
        "printf '#!/bin/sh\\ndate >> /opt/propria/dados/.sistema/marc-04.txt\\n' > %s/04-marcZ.start; chmod 755 %s/04-marcZ.start; "
        "printf '#!/bin/sh\\ndate >> /opt/propria/dados/.sistema/marc-50.txt\\n' > %s/50-marcM.start; chmod 755 %s/50-marcM.start; "
        "rm -f /opt/propria/dados/.sistema/marc-94.txt /opt/propria/dados/.sistema/marc-96.txt /opt/propria/dados/.sistema/marc-98.txt /opt/propria/dados/.sistema/marc-99.txt; "
        "ls %s/ | grep marc; echo FIMPLANTA" % (COMP, COMP, COMP, COMP, COMP))
    ok, seg = root_cmd(g, planta, "FIMPLANTA2", 60)
    print(seg[-500:], flush=True)
finally:
    g.desligar()

g = Guest()
try:
    print("FASE2 shell:", g.esperar("propria> ", 600), flush=True)
    time.sleep(20)
    g.enviar("sair"); g.esperar("MODO TESTE", 60)
    ok, seg = root_cmd(g, "for f in 04 50 94 96 98 99; do printf \"marc-%s=\" $f; cat /opt/propria/dados/.sistema/marc-$f.txt 2>/dev/null | wc -l; done; grep servicos /opt/propria/dados/.sistema/ota.log | tail -2; echo FIMLE", "FIMLE2", 60)
    print(seg[-900:], flush=True)
finally:
    g.desligar()
print("FIM-DEBUG", flush=True)
