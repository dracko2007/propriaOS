#!/usr/bin/env python3
# Diagnostico 2 (1080p): a tela preta e VT, modo ou cliente?
# boot -> root -> fgconsole/chvt 7 -> dumps -> janela minima do
# motor -> log de modeset -> poweroff.
import os, socket, subprocess, threading, time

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
        log = open(os.path.join(BASE, "logs", "serial-diag2.txt"), "ab")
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

def dump_png(g, nome):
    ppm = os.path.join(BASE, nome + ".ppm")
    g.screendump(ppm)
    subprocess.run(["python3", "/home/hatch/workspace/propria-os/build89/ppm2png.py",
                    ppm, os.path.join(BASE, nome + ".png")], capture_output=True)
    print("dump:", nome, flush=True)

httpd = subprocess.Popen(["python3", "-m", "http.server", "8899",
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
g = Guest()
sai = open(os.path.join(BASE, "logs", "diag2.txt"), "w")
try:
    print("shell:", g.esperar("propria> ", 1800), flush=True)
    g.enviar("sair")
    print("root:", g.esperar("MODO TESTE", 60), flush=True)
    for _ in range(60):
        ok, seg = root_cmd(g, "test -S /tmp/.X11-unix/X0 && echo XSIM || echo XNAO", "XFIM", 30)
        if "XSIM" in seg: break
        time.sleep(10)
    time.sleep(30)
    ok, seg = root_cmd(g,
        "echo vt=$(fgconsole 2>/dev/null); cat /sys/class/graphics/fb0/virtual_size 2>/dev/null; "
        "grep -E 'Virtual size|initial mode|modeset.*:.*[0-9]+x[0-9]+' /var/log/Xorg.0.log | tail -6; "
        "echo INFOFIM", "INFOFIM2", 60)
    sai.write("=== INFO ===\n" + seg + "\n"); sai.flush()
    dump_png(g, "diag2-antes")
    ok, seg = root_cmd(g, "chvt 7; sleep 2; echo vt=$(fgconsole); echo CHVTFIM", "CHVTFIM2", 60)
    sai.write("=== CHVT ===\n" + seg + "\n"); sai.flush()
    time.sleep(5)
    dump_png(g, "diag2-chvt7")
    # janela minima do motor (prova de pintura de cliente X)
    ok, seg = root_cmd(g, "wget -q -O /tmp/clicar.py http://10.0.2.2:8899/clicar.py; ls /tmp/clicar.py; echo WGETFIM", "WGETFIM2", 60)
    sai.write("=== WGET ===\n" + seg + "\n"); sai.flush()
    root_cmd(g,
        "printf 'j = janela(\\x22Teste\\x22, 300, 200)\\nmostrar(j)\\nretangulo(j, 0, 0, 300, 200, \\x22#cc2222\\x22)\\nrotulo(j, 20, 90, \\x22JANELA DE TESTE\\x22)\\nesperar_eventos(j)\\n' > /tmp/mini.propria; "
        "cd /opt/propria && (DISPLAY=:0 nohup ./propria-c /tmp/mini.propria > /tmp/mini.log 2>&1 &); sleep 8; "
        "ps w | grep -c '[m]ini.propria'; cat /tmp/mini.log; echo MINIFIM", "MINIFIM2", 120)
    sai.write("=== MINI ===\n" + seg + "\n"); sai.flush()
    time.sleep(3)
    dump_png(g, "diag2-mini")
finally:
    sai.close()
    g.desligar()
    httpd.terminate()
print("FIM DIAG2", flush=True)
