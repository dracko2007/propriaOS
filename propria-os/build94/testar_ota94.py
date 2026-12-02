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

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)

try:
    print("=== BOOT 1: 9.1 pristine + atualizar (Etapa 5) ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell 9.1 abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("boot1: root de teste", g.esperar("MODO TESTE", 60))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 180)
        nota("boot1: hook aplicar-senha", okh and "concluido" in segh)
        ok, seg = root_cmd(g, "python3 -c \"import urllib.request; "
            "urllib.request.urlretrieve('http://10.0.2.2:%d/fixture/foto-exemplo.png',"
            "'/opt/propria/dados/midia/foto-exemplo.png'); print('FIXTURE-OK')\"" % PORTA_HTTP,
            "FIMFIX", 120)
        nota("boot1: fixture foto plantada", ok and "\nFIXTURE-OK" in seg.replace("\r", ""))
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/repo\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF")
        nota("boot1: atualizar.conf gravado", ok)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot1: shell reabriu", g.esperar_delta("propria> ", 240, antes))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 600)
        nota("atualizar: baixou e avisou", ok)
        nota("atualizar: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar: motor 9.2 -> 9.4", "motor: 9.2 -> 9.4" in seg)
        nota("atualizar: apps 9.0 -> 9.2", "apps: 9.0 -> 9.2" in seg)
        nota("atualizar: desktop 9.0.1 -> 9.2", "desktop: 9.0.1 -> 9.2" in seg)
        nota("atualizar: servicos 9.0 -> 9.0.1", "servicos: 9.0 -> 9.0.1" in seg)
        nota("atualizar: shell 9.1 -> 9.1.1 (merge)", "shell: 9.1 -> 9.1.1" in seg)
        print("SEG-ATUALIZAR:", seg[-900:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()

    print("=== BOOT 2: aplicacao + Propria UX ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu", g.esperar("propria> ", 600))
        ok, seg = shell_cmd(g, "versao", "Ambiente: Propria UX", 60)
        nota("versao: mostra Propria UX", ok)
        nota("versao: motor 9.4", "motor Propria 9.4" in seg)
        ok, seg = shell_cmd(g, "ajuda", "FTPS", 60)
        nota("regressao merge: ajuda com FTPS (linha OTA)", ok)
        ok, seg = shell_cmd(g, "discos", "sda", 120)
        nota("regressao merge: discos responde (sem sistema())", ok)
        g.enviar("sair")
        nota("boot2: root por sonda", sonda_root(g))
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/ota.log; "
            "for c in motor apps desktop servicos shell; do "
            "printf '%s=' $c; cat /opt/propria/dados/.sistema/componentes/$c/versao.txt; done; "
            "cd /opt/propria && ./propria-c --versao; ls /usr/lib/libXft.so.2 /usr/lib/libXrender.so.1; "
            "grep -c 'sistema(' sistema/propria_os.propria; grep -c PROPRIA_BASE_DADOS sistema/aplicar-senha.sh", "FIMROOT1", 120)
        nota("ota.log: 5 componentes aplicados", seg.count("componente aplicado:") >= 5)
        nota("versoes ativas 9.4/9.2/9.2/9.0.1/9.1.1",
             all(x in seg.replace("\r", "") for x in
                 ["motor=9.4", "apps=9.2", "desktop=9.2", "servicos=9.0.1", "shell=9.1.1"]))
        nota("motor sombreado = Propria 9.4", "\nPropria 9.4 (motor nativo em C)" in seg.replace("\r", ""))
        print("SEG-ROOT1:", seg[-1200:], flush=True)
        # cadeia.propria no guest (motor 9.4 sombreado)
        ok, seg = root_cmd(g, "cd /opt/propria && ./propria-c apps/cadeia.propria; ./propria-c apps/cadeia.propria verificar", "FIMCADEIA", 120)
        nota("cadeia: cria, salva, carrega e verifica INTEGRA", "INTEGRA" in seg)
        # painel regressao Etapa 2
        token = None
        for _ in range(12):
            try:
                req = urllib.request.Request("http://127.0.0.1:18082/api/login",
                    data=json.dumps({"username": "admin", "password": SENHA}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=10) as r:
                    token = json.loads(r.read().decode())["auth"]
                break
            except Exception:
                time.sleep(5)
        nota("regressao: painel login ok", bool(token))
        if token:
            req = urllib.request.Request("http://127.0.0.1:18082/api/resources/",
                headers={"X-Auth": token})
            with urllib.request.urlopen(req, timeout=15) as r:
                raiz = json.loads(r.read().decode())
            nomes = [i["name"] for i in raiz.get("items", [])]
            nota("regressao: painel sem .config", nomes == ["downloads", "midia"] or ".config" not in nomes)
        # clicar.py no guest
        ok, seg = root_cmd(g, "wget -q -O /tmp/clicar.py http://10.0.2.2:%d/clicar.py; echo PEGOU=$?" % PORTA_HTTP, "FIMCLICAR", 60)
        nota("clicar.py baixado", ok)
        time.sleep(10)
        png, tam = dump_png(g, "ux-barra")
        print("RESOLUCAO-QEMU:", tam, flush=True)
        nota("screenshot barra gravado", os.path.exists(png))
        W, H = tam
        # menu Iniciar: botao Iniciar ~ (48, H-20)
        clicar(g, 48, H - 20)
        png, _ = dump_png(g, "ux-menu")
        nota("screenshot menu gravado", os.path.exists(png))
        clicar(g, 48, H - 20)  # fecha o menu
        # app Fotos aberto -> barra tem de ficar no rodape
        ok, seg = root_cmd(g, "DISPLAY=:0 sh -c 'cd /opt/propria && nohup ./propria-c apps/fotos.propria >/tmp/fotos.log 2>&1 &'; echo FOTOSOK", "FIMFOTOS", 60)
        time.sleep(6)
        png, _ = dump_png(g, "ux-fotos-barra")
        nota("screenshot fotos+barra gravado", os.path.exists(png))
        root_cmd(g, "pkill -f fotos.propria; echo FIMPK", "FIMPK", 30)
        # xrandr 1920x1080 (se o guest tiver a ferramenta/modo)
        ok, seg = root_cmd(g, "DISPLAY=:0 xrandr -s 1920x1080 2>&1; echo FIMXR; DISPLAY=:0 xrandr 2>/dev/null | head -3", "FIMXR2", 60)
        print("XRANDR:", seg[-400:], flush=True)
        time.sleep(3)
        png, tam2 = dump_png(g, "ux-barra-1080")
        print("RESOLUCAO-APOS-XRANDR:", tam2, flush=True)
        # Central de apps: instalar um pacote do repo local
        ok, seg = root_cmd(g, "for p in vlan bridge usb-modeswitch scanelf; do apk info -e $p >/dev/null 2>&1 || echo LIVRE=$p; done; echo FIMLIVRE", "FIMLIVRE", 60)
        print("PACOTES-LIVRES:", seg[-300:], flush=True)
        ok, seg = root_cmd(g, "DISPLAY=:0 sh -c 'cd /opt/propria && nohup ./propria-c apps/central.propria >/tmp/central.log 2>&1 &'; echo CENTRALOK", "FIMCENTRAL", 60)
        time.sleep(8)
        png, _ = dump_png(g, "ux-central")
        nota("screenshot central gravado", os.path.exists(png))
        with open(os.path.join(BASE, "central-estado.txt"), "w") as f:
            f.write(seg)
        root_cmd(g, "pkill -f central.propria; echo FIMPK2", "FIMPK2", 30)
        # Configuracoes: tema vinho + sem segundos, salvar (sessao reinicia)
        ok, seg = root_cmd(g, "DISPLAY=:0 sh -c 'cd /opt/propria && nohup ./propria-c apps/configuracoes.propria >/tmp/cfg.log 2>&1 &'; echo CFGOK", "FIMCFG", 60)
        time.sleep(6)
        png, _ = dump_png(g, "ux-config")
        nota("screenshot config gravado", os.path.exists(png))
        with open(os.path.join(BASE, "janela-config.txt"), "w") as f:
            f.write(str((W, H)))
        time.sleep(2)
        root_cmd(g, "cat /tmp/cfg.log; echo FIMCFGLOG", "FIMCFGLOG", 30)
    finally:
        g.desligar()

    print("=== BOOT 3: persistencia pos-config (se aplicada) ===", flush=True)
    g = Guest()
    try:
        nota("boot3: shell abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("boot3: root por sonda", sonda_root(g))
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.config/ux.conf; echo FIMUXCONF", "FIMUXCONF", 60)
        print("UXCONF:", seg[-400:], flush=True)
        time.sleep(8)
        png, tam = dump_png(g, "ux-boot3")
        nota("screenshot boot3 gravado", os.path.exists(png))
    finally:
        g.desligar()
finally:
    httpd.terminate()
    ok = sum(1 for _, r in resultados if r)
    print(f"\n===== RESULTADO: {ok}/{len(resultados)} =====", flush=True)
    for nome, r in resultados:
        print(("OK: " if r else "FALHOU: ") + nome, flush=True)
    with open(os.path.join(BASE, "logs", "resultado-ota94.txt"), "w") as f:
        f.write(f"{ok}/{len(resultados)}\n")
        for nome, r in resultados:
            f.write(("OK: " if r else "FALHOU: ") + nome + "\n")
