# Verificacao final (build98): sobre o disco do run F (alice e
# bruno criados, Nextcloud ativado, servicos 9.3.3 ativo):
#   boot A: atualizar -> servicos 9.3.4 (correcao do nginx)
#   boot B: NC web (status + login admin), carol + conta NC,
#           RDP da alice com screenshot, capacidade (3 medidas)
#   boot C: regressoes pos-reboot (persistencia, xrdp, eventos)
import json, os, re, shutil, socket, subprocess, threading, time, urllib.request, urllib.error, urllib.parse

BASE = "/home/hatch/workspace/propria-os/build98"
ORIG = os.path.join(BASE, "teste-ota98.img")
IMG = os.path.join(BASE, "teste-diag98.img")
SER = os.path.join(BASE, "ser-diag98.sock")
MON = os.path.join(BASE, "mon-diag98.sock")
PORTA_HTTP = 8898
SENHA_A = "senhaA123"

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "4096", "-smp", "2",
            "-hda", IMG, "-boot", "order=c", "-display", "none",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0,hostfwd=tcp::13389-:3389,hostfwd=tcp::18098-:8082,hostfwd=tcp::18099-:8083",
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
        while self.qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()

def root_cmd(g, cmd, marcador, timeout=120):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def sonda_root(g, tentativas=4):
    for _ in range(tentativas):
        ok, _ = root_cmd(g, "echo SONDA", "FIMSONDA", 30)
        if ok: return True
        time.sleep(3)
    return False

def shell_cmd(g, cmd, trecho, timeout=180):
    antes = len(g.texto())
    g.enviar(cmd)
    ok = g.esperar_delta(trecho, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def contar_fim(g):
    ok, seg = root_cmd(g, "grep -c 'servidor.sh fim' /opt/propria/dados/.sistema/server.log; echo FIMCNT", "FIMCNT2", 60)
    m = re.search(r"\n(\d+)\n", seg)
    return int(m.group(1)) if m else -1

def esperar_fim(g, alvo, timeout=3000):
    ini = time.time()
    while time.time() - ini < timeout:
        n = contar_fim(g)
        print("contagem servidor.sh fim:", n, "alvo:", alvo, flush=True)
        if n >= alvo: return True
        time.sleep(30)
    return False

def abrir_root(g, rotulo):
    nota(rotulo + ": shell abriu", g.esperar("propria> ", 600))
    g.enviar("sair"); nota(rotulo + ": root", g.esperar("MODO TESTE", 60))
    nota(rotulo + ": sonda", sonda_root(g))

def abrir_shell(g, rotulo):
    antes = len(g.texto())
    g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
    nota(rotulo + ": shell reabriu", g.esperar_delta("propria> ", 240, antes))



httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)
try:
    g = Guest()
    try:
        abrir_root(g, "diag")
        ini = time.time(); ok3389 = False
        while time.time() - ini < 2400 and not ok3389:
            ok, seg = root_cmd(g, "netstat -ltn 2>/dev/null | grep ':3389 '; echo FIMW", "FIMW2", 120)
            ok3389 = ":3389" in seg
            if not ok3389: time.sleep(30)
        nota("diag: xrdp ouvindo", ok3389)
        xvfb = subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1400x900x24"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
        env = dict(os.environ); env["DISPLAY"] = ":99"
        rdplog = open(os.path.join(BASE, "logs", "freerdp-diag98.log"), "w")
        rdp = subprocess.Popen(["xfreerdp", "/v:127.0.0.1:13389", "/u:alice",
                                "/p:" + SENHA_A, "/cert:ignore", "/size:1280x800",
                                "/log-level:INFO", "/network:lan", "-themes", "-wallpaper"],
                               env=env, stdout=rdplog, stderr=rdplog)
        time.sleep(45)
        subprocess.run(["scrot", os.path.join(BASE, "rdp-diag.png")], env=env)
        ok, seg = root_cmd(g, "netstat -ltn 2>/dev/null | grep -E ':(3389|5910|5911) '; ps aux | grep -iE 'vnc|sesman' | grep -v grep; echo FIMD1", "FIMD12", 120)
        print("DIAG-NET:", seg[-1200:], flush=True)
        ok, seg = root_cmd(g, "tail -45 /var/log/xrdp-sesman.log; echo FIMD2", "FIMD22", 120)
        print("DIAG-SESMAN:", seg[-2600:], flush=True)
        ok, seg = root_cmd(g, "tail -30 /var/log/xrdp.log; echo FIMD3", "FIMD32", 120)
        print("DIAG-XRDP:", seg[-1800:], flush=True)
        ok, seg = root_cmd(g, "su alice -c 'Xvnc :12 -geometry 800x600 -SecurityTypes None -nolisten tcp -localhost >/tmp/xvnc-manual.log 2>&1 &'; sleep 6; netstat -ltn 2>/dev/null | grep 5912; cat /tmp/xvnc-manual.log | head -20; echo FIMD4", "FIMD42", 120)
        print("DIAG-XVNC-MANUAL:", seg[-1500:], flush=True)
        try: rdp.terminate()
        except OSError: pass
        xvfb.terminate()
    finally:
        g.desligar()
finally:
    httpd.terminate()
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO DIAG: %d/%d ===" % (ok, len(resultados)), flush=True)
