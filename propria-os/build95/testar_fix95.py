import json, os, shutil, socket, subprocess, threading, time, urllib.request

BASE = "/home/hatch/workspace/propria-os/build95"
IMG = os.path.join(BASE, "teste-ota94.img")
SER = os.path.join(BASE, "ser-fix95.sock")
MON = os.path.join(BASE, "mon-fix95.sock")
PORTA_HTTP = 8895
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

def shell_cmd(g, cmd, trecho, timeout=120):
    antes = len(g.texto())
    g.enviar(cmd)
    ok = g.esperar_delta(trecho, timeout, antes)
    return ok, g.texto()[antes:]

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    print("=== BOOT A: OTA v3 encadeando no v2 ===", flush=True)
    g = Guest()
    try:
        nota("bootA: shell abriu", g.esperar("propria> ", 600))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 600)
        nota("bootA: baixou v3", ok)
        nota("bootA: encadeamento conferido", "Corrente de manifestos: encadeamento conferido" in seg.replace("\r", ""))
        nota("bootA: shell 9.2.0 -> 9.2.1", "shell: 9.2.0 -> 9.2.1" in seg)
        nota("bootA: apps 9.3 -> 9.3.1", "apps: 9.3 -> 9.3.1" in seg)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 120)
        nota("bootA: historico 2 manifestos integro", ok and "2 manifesto(s)" in seg.replace("\r", ""))
        print("SEG-HIST2:", seg[-400:], flush=True)
    finally:
        g.desligar()
    print("=== BOOT B: diagnosticos ===", flush=True)
    g = Guest()
    try:
        nota("boot: shell abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("boot: root", g.esperar("MODO TESTE", 60))
        # 1) espelhar manual: diagnostico + efeito
        ok, seg = root_cmd(g, "python3 /opt/propria/sistema/evento.py espelhar; echo RC=$?; "
            "cat /opt/propria/dados/.sistema/eventos.log; echo FIMESP", "FIMESP2", 120)
        print("SEG-ESP:", seg[-900:], flush=True)
        nota("espelhar: atualizacao-aplicada entrou na corrente", "atualizacao-aplicada" in seg)
        # 2) seguranca.py direto com fixture vuln
        ok, seg = root_cmd(g, "mkdir -p /opt/propria/dados/.sistema/secdb; "
            "wget -q -O /opt/propria/dados/.sistema/secdb/main.json http://10.0.2.2:%d/fixture/secdb-vuln-main.json; "
            "wget -q -O /opt/propria/dados/.sistema/secdb/community.json http://10.0.2.2:%d/fixture/secdb-vazio.json; "
            "date '+%%Y-%%m-%%d %%H:%%M:%%S' > /opt/propria/dados/.sistema/secdb/secdb-data.txt; "
            "python3 /opt/propria/sistema/seguranca.py; echo FIMSEG" % (PORTA_HTTP, PORTA_HTTP), "FIMSEG2", 300)
        print("SEG-SEGUR:", seg[-700:], flush=True)
        nota("seguranca.py: AVISO busybox", "AVISO busybox" in seg.replace("\r", ""))
        nota("seguranca.py: CVE-2099-0001", "CVE-2099-0001" in seg)
        nota("seguranca.py: fonte cache", "SECDB-FONTE cache" in seg.replace("\r", ""))
        # 3) saude.py texto direto
        ok, seg = root_cmd(g, "python3 /opt/propria/sistema/saude.py texto; echo FIMSAU", "FIMSAU2", 300)
        print("SEG-SAU:", seg[-500:], flush=True)
        nota("saude.py: sda SMART", "sda: SMART" in seg.replace("\r", ""))
        nota("saude.py: sdb SMART", "sdb: SMART" in seg.replace("\r", ""))
        # 4) adulteracao generica da linha 2 dos eventos
        ok, seg = root_cmd(g, "cp /opt/propria/dados/.sistema/eventos.log /tmp/eventos.bak2; "
            "sed -i '2s/|/|Z/' /opt/propria/dados/.sistema/eventos.log; "
            "python3 /opt/propria/sistema/evento.py verificar; echo FIMAD", "FIMAD2", 60)
        print("SEG-AD:", seg[-400:], flush=True)
        nota("eventos adulterados: QUEBRADA seq=2", "QUEBRADA seq=2" in seg.replace("\r", ""))
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar_delta("propria> ", 240, antes)
        ok, seg = shell_cmd(g, "eventos", "CORRENTE QUEBRADA", 120)
        nota("shell eventos: aponta quebra seq=2", ok and "seq=2" in seg.replace("\r", ""))
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
        root_cmd(g, "cp /tmp/eventos.bak2 /opt/propria/dados/.sistema/eventos.log; "
            "python3 /opt/propria/sistema/evento.py verificar; echo FIMRE", "FIMRE2", 60)
        # 5) shell atualizar com fixture vuln: espera o AVISO (nao so o cabecalho)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar_delta("propria> ", 240, antes)
        ok, seg = shell_cmd(g, "atualizar", "AVISO DE SEGURANCA: busybox", 600)
        nota("shell atualizar: AVISO DE SEGURANCA busybox", ok)
        nota("shell atualizar: CVE listado", "CVE-2099-0001" in seg)
        print("SEG-VIG2:", seg[-600:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
        # 6) painel login com mais paciencia
        token = None
        for _ in range(24):
            try:
                req = urllib.request.Request("http://127.0.0.1:18082/api/login",
                    data=json.dumps({"username": "admin", "password": SENHA}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=10) as r:
                    token = json.loads(r.read().decode()).get("token")
                break
            except Exception:
                time.sleep(5)
        nota("regressao: painel login ok", bool(token))
    finally:
        g.desligar()
finally:
    httpd.terminate()
    ok = sum(1 for _n, o in resultados if o)
    print("\n===== FIX95: %d/%d =====" % (ok, len(resultados)), flush=True)
    for n, o in resultados:
        print(("OK: " if o else "FALHOU: ") + n, flush=True)
