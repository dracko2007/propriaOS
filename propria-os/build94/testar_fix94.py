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

def faixa(im, y0, y1):
    # conta pixels claros numa faixa horizontal (texto/botoes da barra)
    px = im.convert("RGB")
    n = 0
    for y in range(y0, y1):
        for x in range(0, px.width, 7):
            r, gg, b = px.getpixel((x, y))
            if r > 150 and gg > 150 and b > 150:
                n += 1
    return n

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
# NAO recopiar a imagem: este boot usa o disco do aceite (componentes
# ja aplicados); so o MOTOR e trocado pelos bytes novos do repo
# (mesma versao 9.4 corrigida - painel()/posicao()).
try:
    print("=== FIX: motor corrigido + interacoes UX ===", flush=True)
    g = Guest()
    try:
        nota("fix: shell abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("fix: root por sonda", sonda_root(g))
        ok, seg = root_cmd(g, "cd /tmp && wget -q http://10.0.2.2:%d/repo/motor-9.4.tar.gz && "
            "tar xzf motor-9.4.tar.gz -C /opt/propria/dados/.sistema/componentes/motor && "
            "tar xzf motor-9.4.tar.gz -C / && cd /opt/propria && ./propria-c --versao" % PORTA_HTTP, "FIMMOTOR", 120)
        nota("fix: motor corrigido aplicado no disco", ok and "Propria 9.4" in seg)
        # diagnostico do painel (falha do aceite 1)
        ok, seg = root_cmd(g, "netstat -tln 2>/dev/null | grep -E '8082|8080|8443'; ps aux | grep -i fileb | grep -v grep; "
            "wget -qO- --post-data='{\"username\":\"admin\",\"password\":\"propria123\"}' --header='Content-Type: application/json' http://127.0.0.1:8082/api/login | head -c 40; echo; echo FIMDIAG", "FIMDIAG", 90)
        print("DIAG-PAINEL:", seg[-700:], flush=True)
        nota("diag: painel responde login pelo guest", "eyJ" in seg or "token" in seg.lower())
        # reinicia a sessao com o motor novo
        root_cmd(g, "pkill -f desktop_sessao.propria; echo FIMRE", "FIMRE", 30)
        time.sleep(12)
        png, tam = dump_png(g, "fix-barra")
        from PIL import Image
        im = Image.open(png)
        topo = faixa(im, 4, 36)
        rodape = faixa(im, tam[1] - 36, tam[1] - 4)
        print(f"FAIXAS: topo={topo} rodape={rodape} tam={tam}", flush=True)
        nota("fix: barra no RODAPE (faixa clara embaixo >> topo)", rodape > topo * 3 and rodape > 30)
        # menu abre pelo clique no Iniciar (agora no rodape)
        clicar(g, 48, tam[1] - 20)
        png, _ = dump_png(g, "fix-menu")
        nota("fix: screenshot menu gravado", os.path.exists(png))
        clicar(g, 48, tam[1] - 20)
        # fotos aberto -> barra continua no rodape
        root_cmd(g, "DISPLAY=:0 sh -c 'cd /opt/propria && nohup ./propria-c apps/fotos.propria >/tmp/fotos.log 2>&1 &'; echo FIMFOTOS", "FIMFOTOS", 60)
        time.sleep(6)
        png, _ = dump_png(g, "fix-fotos-barra")
        im = Image.open(png)
        rodape = faixa(im, tam[1] - 36, tam[1] - 4)
        nota("fix: barra no rodape COM app Fotos aberto", rodape > 30)
        root_cmd(g, "pkill -f fotos.propria; echo FIMPK", "FIMPK", 30)
        # Central: instalar o vlan (repo local) por cliques
        root_cmd(g, "DISPLAY=:0 sh -c 'cd /opt/propria && nohup ./propria-c apps/central.propria >/tmp/central.log 2>&1 &'; echo FIMCENTRAL", "FIMCENTRAL", 60)
        time.sleep(8)
        png, _ = dump_png(g, "fix-central-antes")
        # janela centralizada (290,127); item vlan: rel (120, 308)
        clicar(g, 290 + 120, 127 + 308, "CLK1")
        time.sleep(1)
        clicar(g, 290 + 66, 127 + 485, "CLK2")   # Instalar
        time.sleep(1)
        png, _ = dump_png(g, "fix-central-confirma")
        clicar(g, 290 + 326, 127 + 485, "CLK3")  # Confirmar
        time.sleep(10)
        png, _ = dump_png(g, "fix-central-depois")
        ok, seg = root_cmd(g, "apk info -e vlan; echo FIMVLAN", "FIMVLAN", 60)
        nota("central: vlan INSTALADO pela Central (apk info confirma)", "\nvlan" in seg.replace("\r", ""))
        root_cmd(g, "pkill -f central.propria; echo FIMPK2", "FIMPK2", 30)
        # Configuracoes: vinho + sem segundos + salvar
        root_cmd(g, "DISPLAY=:0 sh -c 'cd /opt/propria && nohup ./propria-c apps/configuracoes.propria >/tmp/cfg.log 2>&1 &'; echo FIMCFG", "FIMCFG", 60)
        time.sleep(6)
        png, _ = dump_png(g, "fix-config-antes")
        # janela centralizada (330,165): Vinho rel (384,93); segundos rel (90,237); salvar rel (80,381)
        clicar(g, 330 + 384, 165 + 93, "CLKV")
        clicar(g, 330 + 90, 165 + 237, "CLKS")
        png, _ = dump_png(g, "fix-config-escolha")
        clicar(g, 330 + 80, 165 + 381, "CLKOK")
        time.sleep(10)  # sessao reinicia com o tema novo
        png, _ = dump_png(g, "fix-tema-vinho")
        im = Image.open(png).convert("RGB")
        cor_barra = im.getpixel((640, tam[1] - 20))
        print("COR-BARRA-APOS-TEMA:", cor_barra, flush=True)
        nota("config: barra com a paleta VINHO apos salvar", abs(cor_barra[0] - 58) < 14 and abs(cor_barra[1] - 29) < 14 and abs(cor_barra[2] - 38) < 14)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.config/ux.conf; echo FIMUX", "FIMUX", 60)
        nota("config: ux.conf gravado (tema=vinho, segundos=nao)",
             "tema=vinho" in seg and "segundos=nao" in seg)
        print("UXCONF-FIX:", seg[-300:], flush=True)
    finally:
        g.desligar()

    print("=== FIX BOOT 2: persistencia apos reboot ===", flush=True)
    g = Guest()
    try:
        nota("fix2: shell abriu", g.esperar("propria> ", 600))
        time.sleep(10)
        png, tam = dump_png(g, "fix-boot2-vinho")
        im = Image.open(png).convert("RGB")
        cor_barra = im.getpixel((640, tam[1] - 20))
        print("COR-BARRA-BOOT2:", cor_barra, flush=True)
        nota("fix2: tema vinho PERSISTIU apos reboot", abs(cor_barra[0] - 58) < 14 and abs(cor_barra[1] - 29) < 14)
        g.enviar("sair")
        nota("fix2: root por sonda", sonda_root(g))
        ok, seg = root_cmd(g, "apk info -e vlan; cat /opt/propria/dados/.config/ux.conf; echo FIMF2", "FIMF2", 60)
        nota("fix2: vlan continua instalado apos reboot", "\nvlan" in seg.replace("\r", ""))
    finally:
        g.desligar()
finally:
    httpd.terminate()
    ok = sum(1 for _, r in resultados if r)
    print(f"\n===== RESULTADO FIX: {ok}/{len(resultados)} =====", flush=True)
    for nome, r in resultados:
        print(("OK: " if r else "FALHOU: ") + nome, flush=True)
    with open(os.path.join(BASE, "logs", "resultado-fix94.txt"), "w") as f:
        f.write(f"{ok}/{len(resultados)}\n")
        for nome, r in resultados:
            f.write(("OK: " if r else "FALHOU: ") + nome + "\n")
