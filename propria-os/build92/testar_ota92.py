import json, os, shutil, socket, subprocess, threading, time, urllib.request

BASE = "/home/hatch/workspace/propria-os/build92"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.0-combinada-teste.img"
IMG = os.path.join(BASE, "teste-ota92.img")
SER = os.path.join(BASE, "ser-ota92.sock")
MON = os.path.join(BASE, "mon-ota92.sock")
PORTA_HTTP = 8892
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

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)

try:
    print("=== BOOT 1: assistente + fixture + atualizar (Etapa 3) ===", flush=True)
    g = Guest()
    try:
        nota("boot 1: shell abriu (imagem combinada de teste)", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("boot 1: caiu para o root de teste", g.esperar("MODO TESTE", 60))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 180)
        nota("boot 1: hook aplicar-senha (senha dos servicos)", okh and "concluido" in segh)
        ok, seg = root_cmd(g, "python3 -c \"import urllib.request; "
            "urllib.request.urlretrieve('http://10.0.2.2:%d/fixture/foto-exemplo.png',"
            "'/opt/propria/dados/midia/foto-exemplo.png'); print('FIXTURE-OK')\"" % PORTA_HTTP,
            "FIMFIX", 120)
        nota("fixture: foto-exemplo.png plantada em dados/midia", ok and "\nFIXTURE-OK" in seg.replace("\r", ""))
        time.sleep(5)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot 1: shell reabriu apos o hook", g.esperar_delta("propria> ", 240, antes))
        g.enviar("sair")
        nota("boot 1: root confirmado por sonda antes do conf", sonda_root(g))
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/repo\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF")
        nota("atualizar.conf gravado", ok)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot 1: shell reabriu para o atualizar", g.esperar_delta("propria> ", 240, antes))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 600)
        nota("atualizar: baixou e avisou aplicacao no proximo boot", ok)
        nota("atualizar: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar: motor 9.2 -> 9.3", "motor: 9.2 -> 9.3" in seg)
        nota("atualizar: apps 9.0 -> 9.1", "apps: 9.0 -> 9.1" in seg)
        nota("atualizar: desktop 9.0 -> 9.1", "desktop: 9.0 -> 9.1" in seg)
        nota("atualizar: servicos 9.0 -> 9.0.1 (cumulativo)", "servicos: 9.0 -> 9.0.1" in seg)
        nota("atualizar: shell 9.0.1 -> 9.0.2 (cumulativo)", "shell: 9.0.1 -> 9.0.2" in seg)
        print("SEG-ATUALIZAR:", seg[-1200:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()

    print("=== BOOT 2: aplicacao + motor 9.3 + apps na sessao ===", flush=True)
    g = Guest()
    try:
        nota("boot 2: shell abriu (componentes aplicados)", g.esperar("propria> ", 600))
        ok, seg = shell_cmd(g, "versao", "Propria OS", 60)
        nota("regressao: shell 'versao' responde", ok)
        ok, seg = shell_cmd(g, "ajuda", "atualizar", 60)
        nota("regressao: shell 'ajuda' responde", ok)
        ok, seg = shell_cmd(g, "discos", "sda", 120)
        nota("regressao: shell 'discos' responde (sda)", ok)
        g.enviar("sair")
        nota("boot 2: root confirmado por sonda", sonda_root(g))
        time.sleep(8)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/ota.log; "
            "for c in motor apps desktop servicos shell; do "
            "printf '%s=' $c; cat /opt/propria/dados/.sistema/componentes/$c/versao.txt; done; "
            "cd /opt/propria && ./propria-c --versao", "FIMROOT1", 120)
        nota("ota.log: 5 componentes aplicados", seg.count("componente aplicado:") >= 5)
        nota("versoes ativas: motor=9.3 apps=9.1 desktop=9.1 servicos=9.0.1 shell=9.0.2",
             all(x in seg.replace("\r", "") for x in
                 ["motor=9.3", "apps=9.1", "desktop=9.1", "servicos=9.0.1", "shell=9.0.2"]))
        nota("motor sombreado responde Propria 9.3", "\nPropria 9.3 (motor nativo em C)" in seg.replace("\r", ""))
        print("SEG-ROOT1:", seg[-1500:], flush=True)
        # painel (Etapa 2) - re-checagem barata
        token = None
        for _ in range(12):
            try:
                req = urllib.request.Request("http://127.0.0.1:18082/api/login",
                    data=json.dumps({"username": "admin", "password": SENHA}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=10) as r:
                    token = r.read().decode(); break
            except Exception:
                token = None; time.sleep(5)
        nota("regressao Etapa 2: painel login admin ok", bool(token))
        if token:
            req = urllib.request.Request("http://127.0.0.1:18082/api/resources/",
                headers={"X-Auth": token})
            with urllib.request.urlopen(req, timeout=15) as r:
                raiz = json.loads(r.read().decode())
            nomes = [i["name"] for i in raiz.get("items", [])]
            print("PAINEL-RAIZ:", nomes, flush=True)
            nota("regressao Etapa 2: painel raiz sem .config", ".config" not in nomes)
        # --- apps graficos na sessao (DISPLAY=:0 a partir do root) ---
        time.sleep(20)  # sessao grafica assentar
        ok, seg = root_cmd(g, "DISPLAY=:0 sh -c 'cd /opt/propria && "
            "nohup ./propria-c apps/fotos.propria >/tmp/fotos.log 2>&1 &'; sleep 12; "
            "ps aux | grep -c '[f]otos.propria'; cat /tmp/fotos.log", "FIMFOTOS", 180)
        print("SEG-FOTOS:", seg[-600:], flush=True)
        png = screendump_png(g, "vt7-fotos92")
        nota("sessao: screendump do app Fotos capturado", os.path.exists(png))
        root_cmd(g, "pkill -f fotos.propria; sleep 2; echo morto", "FIMMORTE", 60)
        ok, seg = root_cmd(g, "DISPLAY=:0 sh -c 'cd /opt/propria && "
            "nohup ./propria-c apps/vpn.propria >/tmp/vpn.log 2>&1 &'; sleep 12; "
            "ps aux | grep -c '[v]pn.propria'; cat /tmp/vpn.log", "FIMVPN", 180)
        print("SEG-VPN:", seg[-600:], flush=True)
        png = screendump_png(g, "vt7-vpn92")
        nota("sessao: screendump do app VPN capturado", os.path.exists(png))
        root_cmd(g, "pkill -f vpn.propria; echo morto", "FIMMORTE2", 60)
    finally:
        g.desligar()
finally:
    httpd.terminate()

ok = sum(1 for _, r in resultados if r)
print(f"RESULTADO OTA92: {ok}/{len(resultados)}")
with open(os.path.join(BASE, "logs", "resultado-ota92.txt"), "w") as f:
    for n, r in resultados: f.write(("OK " if r else "FALHOU ") + n + "\n")
    f.write(f"RESULTADO OTA92: {ok}/{len(resultados)}\n")
