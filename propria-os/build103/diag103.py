#!/usr/bin/env python3
# Diagnostico: por que a sessao grafica nao pinta em 1920x1080?
# boot (VGA 1080p) -> root -> ps/Xorg log -> roda a sessao em
# primeiro plano com stderr capturado -> screendump -> poweroff.
import os, re, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build103"
IMG = os.path.join(BASE, "teste-a-copia.img")
SER = os.path.join(BASE, "ser-diag.sock")
MON = os.path.join(BASE, "mon-diag.sock")

def mon_cmd(cmd, espera=0.4):
    try:
        m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        m.connect(MON); m.settimeout(3)
        m.sendall((cmd + "\n").encode()); time.sleep(espera); m.close()
    except OSError: pass

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "2048",
            "-hda", IMG,
            "-boot", "order=c", "-display", "none",
            "-vga", "none",
            "-device", "VGA,vgamem_mb=64,xres=1920,yres=1080",
            "-usb", "-device", "usb-tablet",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0",
            "-device", "e1000,netdev=n0",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None
        for _ in range(300):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SER); s.settimeout(2); self.sock = s; break
            except OSError: time.sleep(0.5)
        if self.sock is None: raise RuntimeError("serial nao conectou")
        self.buf = []; self.lock = threading.Lock(); self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()
        threading.Thread(target=self._digitador, daemon=True).start()
    def _digitador(self):
        ini = time.time(); feitos = set()
        while self.vivo and self.qemu.poll() is None:
            t = time.time() - ini
            cego = False
            for marca in (35, 130, 360, 600, 900, 1200):
                if t > marca and marca not in feitos and len(self.texto()) == 0:
                    cego = True
            if cego:
                for k in ("l", "t", "s"):
                    mon_cmd("sendkey " + k, 0.25)
                mon_cmd("sendkey ret", 0.5)
                for marca in (35, 130, 360, 600, 900, 1200):
                    if t > marca: feitos.add(marca)
                time.sleep(5); continue
            time.sleep(3)
    def _leitor(self):
        log = open(os.path.join(BASE, "logs", "serial-diag.txt"), "ab")
        while self.vivo:
            try:
                b = self.sock.recv(4096)
                if not b: break
                log.write(b); log.flush()
                with self.lock: self.buf.append(b.decode("utf-8", "replace"))
            except (socket.timeout, TimeoutError): continue
            except OSError: break
        log.close()
    def texto(self):
        with self.lock: return "".join(self.buf)
    def esperar(self, trecho, timeout):
        return self.esperar_delta(trecho, timeout, 0)
    def esperar_delta(self, trecho, timeout, desde):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto()[desde:]: return True
            if self.qemu.poll() is not None: return False
            time.sleep(0.5)
        return False
    def enviar(self, s):
        try: self.sock.sendall((s + "\n").encode())
        except OSError: pass
    def screendump(self, ppm):
        mon_cmd("screendump " + ppm, 1.2)
    def desligar(self):
        self.enviar("poweroff")
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()

def root_cmd(g, cmd, marcador, timeout=120):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

g = Guest()
sai = open(os.path.join(BASE, "logs", "diag.txt"), "w")
try:
    print("shell:", g.esperar("propria> ", 1800), flush=True)
    g.enviar("sair")
    print("root:", g.esperar("MODO TESTE", 60), flush=True)
    # espera o X subir (a sessao auto-inicia)
    for _ in range(60):
        ok, seg = root_cmd(g, "test -S /tmp/.X11-unix/X0 && echo XSIM || echo XNAO", "XFIM", 30)
        if "XSIM" in seg: break
        time.sleep(10)
    print("X socket presente", flush=True)
    time.sleep(30)
    ok, seg = root_cmd(g, "ps w | grep -E 'Xorg|icewm|pcmanfm|propria-c|desktop' | grep -v grep; echo PSFIM", "PSFIM2", 60)
    sai.write("=== PS ===\n" + seg + "\n"); sai.flush()
    ok, seg = root_cmd(g, "tail -25 /var/log/Xorg.0.log 2>/dev/null || tail -25 /opt/propria/dados/.config/Xorg.0.log 2>/dev/null || ls /var/log/; echo LOGFIM", "LOGFIM2", 60)
    sai.write("=== XORG LOG ===\n" + seg + "\n"); sai.flush()
    g.screendump(os.path.join(BASE, "diag-tela1.ppm"))
    subprocess.run(["python3", "/home/hatch/workspace/propria-os/build89/ppm2png.py",
                    os.path.join(BASE, "diag-tela1.ppm"),
                    os.path.join(BASE, "diag-tela1.png")], capture_output=True)
    print("dump1 feito", flush=True)
    # sessao em primeiro plano, stderr visivel
    ok, seg = root_cmd(g,
        "cd /opt/propria && DISPLAY=:0 timeout 25 ./propria-c apps/desktop_sessao.propria > /tmp/sessao.log 2>&1; "
        "echo rc=$?; head -20 /tmp/sessao.log; echo SESFIM", "SESFIM2", 120)
    sai.write("=== SESSAO FG ===\n" + seg + "\n"); sai.flush()
    print("sessao fg rodada", flush=True)
finally:
    sai.close()
    g.desligar()
print("FIM DIAG", flush=True)
