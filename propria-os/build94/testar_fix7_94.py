import json, os, shutil, socket, subprocess, threading, time, urllib.request

BASE = "/home/hatch/workspace/propria-os/build94"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.1-combinada-teste.img"
IMG = os.path.join(BASE, "teste-ota94.img")
SER = os.path.join(BASE, "ser-ota94.sock")
MON = os.path.join(BASE, "mon-ota94.sock")
PORTA_HTTP = 8894
SENHA = "propria123"

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "2048",
            "-hda", IMG, "-boot", "order=c", "-display", "none",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0,hostfwd=tcp::18082-:8082",
            "-device", "e1000,netdev=n0", "-no-reboot",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None
        for _ in range(100):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SER); s.settimeout(2); self.sock = s; break
            except OSError: time.sleep(0.2)
        if self.sock is None: raise RuntimeError("serial nao conectou")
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
    def mon(self, c, espera=1.0):
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.connect(MON); s.settimeout(5)
            s.sendall((c + "\n").encode()); time.sleep(espera)
            try: s.recv(65536)
            except socket.timeout: pass
            s.close()
        except OSError as e:
            print("MON FALHOU:", e, flush=True)
    def desligar(self):
        try: self.enviar("poweroff")
        except OSError: pass
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 90: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()
    def matar(self):
        self.vivo = False; self.qemu.terminate()
        try: self.qemu.wait(timeout=10)
        except subprocess.TimeoutExpired: self.qemu.kill()

def root_cmd(g, cmd, marcador, timeout=90):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:]

def sonda_root(g, tentativas=4):
    for _ in range(tentativas):
        ok, _seg = root_cmd(g, "echo SONDA", "FIMSONDA", 30)
        if ok: return True
        time.sleep(3)
    return False

def shell_cmd(g, cmd, trecho, timeout=120):
    antes = len(g.texto())
    g.enviar(cmd)
    ok = g.esperar_delta(trecho, timeout, antes)
    return ok, g.texto()[antes:]

def screendump_png(g, nome):
    ppm = os.path.join(BASE, nome + ".ppm")
    png = os.path.join(BASE, nome + ".png")
    g.mon("sendkey ctrl-alt-f7", 2)
    time.sleep(3)
    g.mon(f"screendump {ppm}", 2)
    time.sleep(2)
    from PIL import Image
    Image.open(ppm).save(png)
    return png


def dump_png(g, nome, vt7=True):
    if vt7:
        g.mon("sendkey ctrl-alt-f7", 2)
        time.sleep(3)
    ppm = os.path.join(BASE, nome + ".ppm")
    png = os.path.join(BASE, nome + ".png")
    g.mon(f"screendump {ppm}", 2)
    time.sleep(2)
    from PIL import Image
    im = Image.open(ppm)
    im.save(png)
    return png, im.size

def clicar(g, x, y, marcador="CLIQUEI"):
    ok, seg = root_cmd(g, f"DISPLAY=:0 python3 /tmp/clicar.py {x} {y}; echo {marcador}", marcador, 60)
    time.sleep(2)
    return ok


def dump_png(g, nome, vt7=True):
    if vt7:
        g.mon("sendkey ctrl-alt-f7", 2)
        time.sleep(3)
    ppm = os.path.join(BASE, nome + ".ppm")
    png = os.path.join(BASE, nome + ".png")
    g.mon(f"screendump {ppm}", 2)
    time.sleep(2)
    from PIL import Image
    im = Image.open(ppm)
    im.save(png)
    return png, im.size

def clicar(g, x, y, marcador="CLIQUEI"):
    ok, seg = root_cmd(g, f"DISPLAY=:0 python3 /tmp/clicar.py {x} {y}; echo {marcador}", marcador, 60)
    time.sleep(2)
    return ok

def localizar(g, trecho, marcador="FIMLOC"):
    ok, seg = root_cmd(g, f"DISPLAY=:0 python3 /tmp/localizar.py '{trecho}'; echo {marcador}", marcador, 60)
    import re
    m = re.findall(r"\n(\d+) (\d+) (\d+) (\d+)", seg.replace("\r", ""))
    if m:
        return tuple(int(v) for v in m[-1])
    return None

def esperar_janela(g, trecho, tentativas=10):
    for _ in range(tentativas):
        geo = localizar(g, trecho)
        if geo: return geo
        time.sleep(5)
    return None

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    print("=== FIX7: OTA desktop 9.2.1 (fundo) ===", flush=True)
    g = Guest()
    try:
        nota("fix7: shell abriu", g.esperar("propria> ", 600))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 600)
        nota("fix7: atualizar baixou desktop 9.2.1", "desktop: 9.2 -> 9.2.1" in seg)
        nota("fix7: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        print("ATU-SEG:", seg[-300:], flush=True)
    finally:
        g.desligar()
    print("=== FIX7 BOOT 2: fundo vinho ===", flush=True)
    g = Guest()
    try:
        nota("fix7b: shell abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("fix7b: root por sonda", sonda_root(g))
        ok, seg = root_cmd(g, "wget -q -O /tmp/localizar.py http://10.0.2.2:%d/localizar.py; echo PEGOU" % PORTA_HTTP, "FIMDL", 60)
        geo = esperar_janela(g, "Barra Propria", tentativas=24)
        print("GEO-BARRA:", geo, flush=True)
        nota("fix7b: sessao de pe", geo is not None)
        time.sleep(4)
        png, tam = dump_png(g, "fix7-fundo-vinho")
        from PIL import Image
        im = Image.open(png).convert("RGB")
        fundo = im.getpixel((100, 400))
        barra = im.getpixel((640, tam[1] - 20))
        print("FUNDO:", fundo, "BARRA:", barra, flush=True)
        nota("fix7b: FUNDO do desktop VINHO", abs(fundo[0] - 58) < 14 and abs(fundo[1] - 29) < 14 and abs(fundo[2] - 38) < 14)
        nota("fix7b: barra VINHO", abs(barra[0] - 58) < 14 and abs(barra[1] - 29) < 14)
        ok, seg = root_cmd(g, "grep desktop_bg /etc/xdg/pcmanfm/default/pcmanfm.conf; cat /opt/propria/versoes/desktop.txt 2>/dev/null; ls /opt/propria/.componentes 2>/dev/null; echo FIMV", "FIMV", 60)
        print("VER-SEG:", seg[-400:], flush=True)
    finally:
        g.desligar()
finally:
    httpd.terminate()
    ok = sum(1 for _, r in resultados if r)
    print(f"\n===== RESULTADO FIX7: {ok}/{len(resultados)} =====", flush=True)
    for nome, r in resultados:
        print(("OK: " if r else "FALHOU: ") + nome, flush=True)
    with open(os.path.join(BASE, "logs", "resultado-fix7-94.txt"), "w") as f:
        f.write(f"{ok}/{len(resultados)}\n")
        for nome, r in resultados:
            f.write(("OK: " if r else "FALHOU: ") + nome + "\n")
