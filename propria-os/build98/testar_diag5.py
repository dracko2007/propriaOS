# Verificacao final (build98): sobre o disco do run F (alice e
# bruno criados, Nextcloud ativado, servicos 9.3.3 ativo):
#   boot A: atualizar -> servicos 9.3.4 (correcao do nginx)
#   boot B: NC web (status + login admin), carol + conta NC,
#           RDP da alice com screenshot, capacidade (3 medidas)
#   boot C: regressoes pos-reboot (persistencia, xrdp, eventos)
import json, os, re, shutil, socket, subprocess, threading, time, urllib.request, urllib.error, urllib.parse

BASE = "/home/hatch/workspace/propria-os/build98"
ORIG = os.path.join(BASE, "teste-diag4.img")
IMG = os.path.join(BASE, "teste-diag5.img")
SER = os.path.join(BASE, "ser-diag5.sock")
MON = os.path.join(BASE, "mon-diag5.sock")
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
    print("=== DIAG5 BOOT 1: injeta servidor.sh 9.3.8 ===", flush=True)
    g = Guest()
    try:
        abrir_root(g, "boot1")
        ok, seg = root_cmd(g,
            "cd /opt/propria/dados/.sistema/componentes/servicos/opt/propria/sistema/server && "
            "wget -q http://10.0.2.2:8898/componentes/servicos/opt/propria/sistema/server/servidor.sh -O servidor.sh && "
            "grep -c 'chmod 755 /etc/xrdp/startwm.sh' servidor.sh; echo FIMINJ", "FIMINJ2", 120)
        print("SEG-INJ:", seg[-300:], flush=True)
        nota("boot1: servidor.sh 9.3.8 injetado", "chmod 755 /etc/xrdp/startwm.sh" in seg)
        root_cmd(g, "sync", "FIMS", 30)
    finally:
        g.desligar()
    print("=== DIAG5 BOOT 2: RDP + capacidade ===", flush=True)
    g = Guest()
    try:
        abrir_root(g, "boot2")
        n0 = contar_fim(g); print("fim pre:", n0, flush=True)
        nota("boot2: servidor.sh concluiu", esperar_fim(g, n0 + 1))
        ok, seg = root_cmd(g, "ls -l /etc/xrdp/startwm.sh; grep MemAvailable /proc/meminfo; free -m; echo FIMBASE", "FIMBASE2", 120)
        print("SEG-BASE:", seg[-600:], flush=True)
        nota("boot2: startwm.sh legivel por todos (755)", "-rwxr-xr-x" in seg)
        m = re.search(r"MemAvailable:\s+(\d+)", seg)
        globals()["MEM_BASE"] = int(m.group(1)) if m else -1
        mf = re.search(r"Mem:\s+(\d+)\s+(\d+)", seg)
        globals()["RAM_BASE_USADA"] = int(mf.group(2)) if mf else -1
        xvfb = subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1400x900x24"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
        env = dict(os.environ); env["DISPLAY"] = ":99"
        rdplog = open(os.path.join(BASE, "logs", "freerdp-diag5.log"), "w")
        rdp = subprocess.Popen(["xfreerdp", "/v:127.0.0.1:13389", "/u:alice",
                                "/p:" + SENHA_A, "/cert:ignore", "/size:1280x800",
                                "/log-level:INFO", "/network:lan", "-themes", "-wallpaper"],
                               env=env, stdout=rdplog, stderr=rdplog)
        time.sleep(90)
        subprocess.run(["scrot", os.path.join(BASE, "rdp-alice-diag5.png")], env=env)
        time.sleep(60)
        subprocess.run(["scrot", os.path.join(BASE, "rdp-alice-diag5b.png")], env=env)
        nota("DIAG5-P2: xfreerdp vivo", rdp.poll() is None)
        ok, seg = root_cmd(g,
            "netstat -ltn 2>/dev/null | grep ':5910 '; ps -eo user,comm | awk '$1==\"alice\"' | wc -l; echo ---LOGSESSAO; "
            "head -3 /opt/propria/dados/usuarios/alice/desktop-remoto.log 2>/dev/null; echo ---; "
            "for p in /proc/[0-9]*/cmdline; do tr '\\0' ' ' < $p 2>/dev/null; echo; done | grep -c desktop_sessao; echo FIMRDP", "FIMRDP2", 120)
        print("SEG-RDP:", seg[-1000:], flush=True)
        mn = re.search(r"\n(\d+)\n---LOGSESSAO", seg)
        nproc = int(mn.group(1)) if mn else 0
        md = re.search(r"---\n(\d+)\nFIMRDP", seg)
        ndesk = int(md.group(1)) if md else 0
        print("RDP counts: alice=%d desktop_sessao=%d" % (nproc, ndesk), flush=True)
        nota("DIAG5-P2: sessao da alice ativa (5910 + processos + desktop_sessao + log)",
             ":5910" in seg and nproc >= 4 and ndesk >= 1 and "sessao remota" in seg)
        ok, seg = root_cmd(g,
            "grep MemAvailable /proc/meminfo; free -m; echo ---RSSALICE; "
            "ps -eo user,rss,comm | awk '$1==\"alice\"{s+=$2} END {print s}'; "
            "ps -eo user,rss,comm | awk '$1==\"alice\"'; echo FIMCAP1", "FIMCAP12", 120)
        print("SEG-CAP1:", seg[-1200:], flush=True)
        m = re.search(r"MemAvailable:\s+(\d+)", seg)
        globals()["MEM_SESSAO"] = int(m.group(1)) if m else -1
        mf = re.search(r"Mem:\s+(\d+)\s+(\d+)", seg)
        globals()["RAM_SESSAO_USADA"] = int(mf.group(2)) if mf else -1
        mr = re.search(r"---RSSALICE\s*\n\s*(\d+)", seg)
        globals()["RSS_ALICE"] = int(mr.group(1)) if mr else (
            sum(int(x) for x in re.findall(r"(?m)^alice\s+(\d+)\s", seg)) or -1)
        nota("DIAG5-P6: medida da sessao capturada",
             globals()["MEM_SESSAO"] > 0 and globals()["RSS_ALICE"] > 0)
        root_cmd(g, "su alice -c 'DISPLAY=:10 XAUTHORITY=/opt/propria/dados/usuarios/alice/.Xauthority nohup firefox-esr about:blank >/tmp/ff-alice.log 2>&1 &'; echo FIMFFL", "FIMFFL2", 60)
        time.sleep(75)
        subprocess.run(["scrot", os.path.join(BASE, "rdp-alice-diag5-firefox.png")], env=env)
        ok, seg = root_cmd(g,
            "grep MemAvailable /proc/meminfo; free -m; echo ---RSSALICE; "
            "ps -eo user,rss,comm | awk '$1==\"alice\"{s+=$2} END {print s}'; "
            "ps -eo user,rss,comm | awk '$1==\"alice\"' | head -14; echo FIMCAP2", "FIMCAP22", 120)
        print("SEG-CAP2:", seg[-1300:], flush=True)
        m = re.search(r"MemAvailable:\s+(\d+)", seg)
        globals()["MEM_FF"] = int(m.group(1)) if m else -1
        mf = re.search(r"Mem:\s+(\d+)\s+(\d+)", seg)
        globals()["RAM_FF_USADA"] = int(mf.group(2)) if mf else -1
        mr = re.search(r"---RSSALICE\s*\n\s*(\d+)", seg)
        globals()["RSS_ALICE_FF"] = int(mr.group(1)) if mr else (
            sum(int(x) for x in re.findall(r"(?m)^alice\s+(\d+)\s", seg)) or -1)
        nota("DIAG5-P6: medida sessao+Firefox capturada",
             globals()["MEM_FF"] > 0 and globals()["RSS_ALICE_FF"] > 0)
        try: rdp.terminate()
        except OSError: pass
        xvfb.terminate()
        ok, seg = root_cmd(g, "python3 /opt/propria/sistema/evento.py verificar; echo FIMEV", "FIMEV2", 60)
        nota("DIAG5: eventos integros", "INTEGRA" in seg)
    finally:
        g.desligar()
finally:
    httpd.terminate()
    cap = {k: globals().get(k) for k in ("MEM_BASE", "MEM_SESSAO", "MEM_FF",
           "RAM_BASE_USADA", "RAM_SESSAO_USADA", "RAM_FF_USADA", "RSS_ALICE", "RSS_ALICE_FF")}
    with open(os.path.join(BASE, "logs", "capacidade-diag5.json"), "w") as f:
        json.dump(cap, f, indent=1)
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO DIAG5: %d/%d ===" % (ok, len(resultados)), flush=True)
    print("CAPACIDADE DIAG5:", cap, flush=True)
    with open(os.path.join(BASE, "logs", "aceite-diag5.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO DIAG5: %d/%d ===\n" % (ok, len(resultados)))
        f.write("CAPACIDADE DIAG5: %s\n" % cap)
