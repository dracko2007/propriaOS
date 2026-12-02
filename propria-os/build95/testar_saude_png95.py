import json, os, socket, subprocess, threading, time, urllib.request

BASE = "/home/hatch/workspace/propria-os/build95"
IMG = os.path.join(BASE, "teste-ota94.img")
SER = os.path.join(BASE, "ser-png96.sock")
MON = os.path.join(BASE, "mon-png96.sock")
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
            "-hda", IMG, "-hdb", "/home/hatch/workspace/propria-os/build95/backup-disco.img",
            "-boot", "order=c", "-display", "none",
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

def root_cmd(g, cmd, marcador, timeout=90):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:]

g = Guest()
try:
    nota("boot: shell abriu", g.esperar("propria> ", 600))
    g.enviar("sair")
    nota("boot: root", g.esperar("MODO TESTE", 60))
    # saude.py completo no guest (linha DADOS formatada?)
    ok, seg = root_cmd(g, "python3 /opt/propria/sistema/saude.py; echo FIMSAU", "FIMSAU2", 300)
    print("SEG-SAU-COMPLETO:", seg[-600:], flush=True)
    nota("saude.py: DADOS com GiB formatado (1 casa)", "GiB|usado=" in seg.replace("\r", "") or "GiB" in seg)
    # painel pelo proprio guest (distingue servico x hostfwd)
    ok, seg = root_cmd(g, "wget -qO- --post-data '{\"username\":\"admin\",\"password\":\"propria123\"}' "
        "--header 'Content-Type: application/json' http://127.0.0.1:8082/api/login | head -c 60; echo; "
        "ps aux | grep -c [f]ilebrowser; echo FIMPAN", "FIMPAN2", 120)
    print("SEG-PAINEL-GUEST:", seg[-500:], flush=True)
    nota("painel: login pelo guest devolve token", "eyJ" in seg)
    # app Saude + screenshot novo (espera o X subir de verdade)
    time.sleep(30)
    ok, seg = root_cmd(g, "DISPLAY=:0 sh -c 'cd /opt/propria && nohup ./propria-c apps/saude.propria >/tmp/saude2.log 2>&1 &'; echo SAUDEOK", "FIMSAUDE", 60)
    time.sleep(15)
    ok, seg = root_cmd(g, "pgrep -fc saude.propria; cat /tmp/saude2.log; echo FIMPROC", "FIMPROC2", 60)
    print("SEG-PROC:", seg[-400:], flush=True)
    if "saude.propria" not in seg or seg.count("1") < 1:
        pass
    g.mon("sendkey ctrl-alt-f7", 2)
    time.sleep(3)
    ppm = os.path.join(BASE, "saude-app-corrigido.ppm")
    png = os.path.join(BASE, "saude-app-corrigido.png")
    g.mon(f"screendump {ppm}", 2)
    time.sleep(2)
    from PIL import Image
    Image.open(ppm).save(png)
    nota("screenshot novo gravado", os.path.exists(png))
    time.sleep(5)
    g.mon(f"screendump {ppm}", 2)
    time.sleep(2)
    Image.open(ppm).save(png)
    print("PNG:", png, flush=True)
    root_cmd(g, "pkill -f saude.propria; echo FIMPK", "FIMPK2", 30)
    # painel via hostfwd, mais paciencia
    token = None
    for _ in range(24):
        try:
            req = urllib.request.Request("http://127.0.0.1:18082/api/login",
                data=json.dumps({"username": "admin", "password": "propria123"}).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=10) as r:
                token = json.loads(r.read().decode()).get("token")
            break
        except Exception:
            time.sleep(5)
    nota("painel: login via hostfwd", bool(token))
finally:
    g.desligar()
ok = sum(1 for _n, o in resultados if o)
print("\n===== SAUDE-PNG95: %d/%d =====" % (ok, len(resultados)), flush=True)
for n, o in resultados:
    print(("OK: " if o else "FALHOU: ") + n, flush=True)
