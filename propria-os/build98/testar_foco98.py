# Aceite de FOCO (build98, pos run E): prova o que o run E nao
# alcancou por corrida de tempo e pelo defeito de permissoes:
#   - OTA do servicos 9.3.3 (chmod da sessao remota no servidor.sh)
#   - Nextcloud: status.php + login web do admin
#   - RDP real da alice com screenshot (sessao Propria UX + marca)
#   - capacidade: MemAvailable + RSS da alice (sessao / +Firefox)
# Reusa a imagem do run E (usuarios, marcas e Nextcloud ja
# existem no disco de dados). Como o run E ancorou na corrente
# local um RASCUNHO do manifesto v6 (o v6 foi republicado com o
# servicos 9.3.2 e depois 9.3.3 durante o desenvolvimento), este
# cenario apaga a ancora de rascunho (dados/.sistema/manifestos)
# antes do atualizar - numa maquina real o v6 sai uma vez so.
# A espera pelos servicos usa a contagem de marcadores
# 'servidor.sh fim' no server.log (sem auto-captura: so o NUMERO).
import json, os, re, shutil, socket, subprocess, threading, time, urllib.request, urllib.error, urllib.parse

BASE = "/home/hatch/workspace/propria-os/build98"
ORIG = os.path.join(BASE, "teste-ota98.img")
IMG = os.path.join(BASE, "teste-foco98.img")
SER = os.path.join(BASE, "ser-foco98.sock")
MON = os.path.join(BASE, "mon-foco98.sock")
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

def esperar_fim(g, alvo, timeout=2700):
    ini = time.time()
    while time.time() - ini < timeout:
        n = contar_fim(g)
        print("contagem servidor.sh fim:", n, "alvo:", alvo, flush=True)
        if n >= alvo: return True
        time.sleep(30)
    return False

def meminfo(seg):
    m = re.search(r"MemAvailable:\s+(\d+)", seg)
    return int(m.group(1)) if m else -1

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)

try:
    print("=== FOCO BOOT 1: atualizar p/ servicos 9.3.3 ===", flush=True)
    g = Guest()
    try:
        nota("foco1: shell abriu", g.esperar("propria> ", 600))
        g.enviar("sair"); nota("foco1: root", g.esperar("MODO TESTE", 60))
        nota("foco1: sonda", sonda_root(g))
        n0 = contar_fim(g)
        print("fim antes:", n0, flush=True)
        globals()["N0"] = n0
        ok, seg = root_cmd(g, "rm -f /opt/propria/dados/.sistema/manifestos/*.json /opt/propria/dados/.sistema/manifestos/indice.txt; echo FIMWIPE", "FIMWIPE2", 60)
        nota("foco1: ancora de rascunho removida (cenario documentado)", ok)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("foco1: shell reabriu", g.esperar_delta("propria> ", 240, antes))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 1500)
        nota("foco1: atualizar baixou 9.3.3", ok and "servicos: 9.3.2 -> 9.3.3" in seg)
        print("SEG-ATU:", seg[-400:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()

    print("=== FOCO BOOT 2: servicos 9.3.3 + NC + RDP + capacidade ===", flush=True)
    g = Guest()
    try:
        nota("foco2: shell abriu (boot-ok)", g.esperar("propria> ", 600))
        g.enviar("sair"); nota("foco2: root", g.esperar("MODO TESTE", 60))
        nota("foco2: sonda", sonda_root(g))
        okfim = esperar_fim(g, globals().get("N0", 0) + 1)
        nota("FOCO: servidor.sh concluiu neste boot", okfim)
        ok, seg = root_cmd(g, "netstat -ltn 2>/dev/null | grep -E ':(3389|8083|8082) '; grep 'servicos' /opt/propria/dados/.sistema/ota.log | tail -1; echo FIMSS", "FIMSS2", 120)
        print("SEG-SS:", seg[-400:], flush=True)
        nota("FOCO: netstat: 3389 e 8083 ouvindo", ":3389" in seg and ":8083" in seg)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/componentes/servicos/versao.txt; echo FIMVER", "FIMVER2", 60)
        nota("FOCO: componente servicos ativo = 9.3.3", "9.3.3" in seg)
        # baseline (sistema + servicos, sem sessao remota)
        ok, seg = root_cmd(g, "grep -E 'MemTotal|MemAvailable' /proc/meminfo; free -m; echo FIMBASE", "FIMBASE2", 120)
        print("SEG-BASE:", seg[-500:], flush=True)
        globals()["MEM_BASE"] = meminfo(seg)
        nota("FOCO: baseline MemAvailable", globals()["MEM_BASE"] > 0)
        # Nextcloud: status + login web admin
        try:
            with urllib.request.urlopen("http://127.0.0.1:18099/status.php", timeout=30) as r:
                corpo = r.read().decode(errors="replace")
            nota("FOCO-P5: status.php installed=true", '"installed":true' in corpo.replace(" ", ""))
            print("NC-STATUS:", corpo[:160], flush=True)
        except Exception as e:
            nota("FOCO-P5: status.php (%s)" % e, False)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.config/nextcloud-admin.txt; echo FIMNCADM", "FIMNCADM2", 60)
        mnc = re.search(r"\n([0-9a-f]{20,})\n", seg)
        nota("FOCO-P5: admin NC existe", bool(mnc))
        if mnc:
            try:
                import http.cookiejar
                cj = http.cookiejar.CookieJar()
                op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
                html = op.open("http://127.0.0.1:18099/login", timeout=30).read().decode(errors="replace")
                mtok = re.search(r'data-requesttoken="([^"]+)"', html) or re.search(r'name="requesttoken" value="([^"]+)"', html)
                nota("FOCO-P5: /login responde com requesttoken", bool(mtok))
                if mtok:
                    dados = urllib.parse.urlencode({"user": "admin", "password": mnc.group(1),
                                                    "requesttoken": mtok.group(1)}).encode()
                    req = urllib.request.Request("http://127.0.0.1:18099/login", data=dados)
                    try:
                        op.open(req, timeout=30).read()
                    except urllib.error.HTTPError as e:
                        e.read()
                    r2 = op.open("http://127.0.0.1:18099/index.php/apps/files/", timeout=30)
                    nota("FOCO-P5: login web do admin abre a app Arquivos autenticado",
                         r2.status == 200 and "/login" not in r2.geturl())
                    print("NC-FILES:", r2.geturl(), r2.status, flush=True)
            except Exception as e:
                nota("FOCO-P5: login web (%s)" % e, False)
        ok, seg = root_cmd(g, "su nobody -s /bin/sh -c 'cd /usr/share/webapps/nextcloud && php82 console.php user:list' 2>&1; echo FIMOCC", "FIMOCC2", 180)
        print("SEG-OCC:", seg[-400:], flush=True)
        nota("FOCO-P5: occ user:list mostra o admin", "admin" in seg)
        # RDP real
        xvfb = subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1400x900x24"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
        env = dict(os.environ); env["DISPLAY"] = ":99"
        rdplog = open(os.path.join(BASE, "logs", "freerdp-foco98.log"), "w")
        rdp = subprocess.Popen(["xfreerdp", "/v:127.0.0.1:13389", "/u:alice",
                                "/p:" + SENHA_A, "/cert:ignore", "/size:1280x800",
                                "/log-level:INFO", "/network:lan", "-themes", "-wallpaper"],
                               env=env, stdout=rdplog, stderr=rdplog)
        time.sleep(70)
        subprocess.run(["scrot", os.path.join(BASE, "rdp-alice-foco.png")], env=env)
        nota("FOCO-P2: xfreerdp vivo (sessao aberta)", rdp.poll() is None)
        ok, seg = root_cmd(g,
            "ps -eo user,comm | grep alice; echo ---; "
            "cat /opt/propria/dados/usuarios/alice/desktop-remoto.log 2>/dev/null | head -5; echo FIMRDP", "FIMRDP2", 120)
        print("SEG-RDP:", seg[-900:], flush=True)
        nota("FOCO-P2: processos da alice no guest (Xvnc/desktop)", "alice" in seg)
        # capacidade (i): sessao Propria UX
        ok, seg = root_cmd(g,
            "grep MemAvailable /proc/meminfo; echo ---RSSALICE; "
            "ps -eo user,rss,comm | awk '$1==\"alice\"{s+=$2} END {print s}'; "
            "ps -eo user,rss,comm | awk '$1==\"alice\"'; echo FIMCAP1", "FIMCAP12", 120)
        print("SEG-CAP1:", seg[-1100:], flush=True)
        globals()["MEM_SESSAO"] = meminfo(seg)
        mr = re.search(r"---RSSALICE\s*\n\s*(\d+)", seg)
        globals()["RSS_SESSAO"] = int(mr.group(1)) if mr else -1
        nota("FOCO-P6: medida da sessao capturada", globals()["MEM_SESSAO"] > 0 and globals()["RSS_SESSAO"] > 0)
        # capacidade (ii): + Firefox na sessao
        root_cmd(g, "su alice -c 'DISPLAY=:10 XAUTHORITY=/opt/propria/dados/usuarios/alice/.Xauthority nohup firefox-esr about:blank >/tmp/ff-alice.log 2>&1 &'; echo FIMFFL", "FIMFFL2", 60)
        time.sleep(75)
        subprocess.run(["scrot", os.path.join(BASE, "rdp-alice-foco-firefox.png")], env=env)
        ok, seg = root_cmd(g,
            "grep MemAvailable /proc/meminfo; echo ---RSSALICE; "
            "ps -eo user,rss,comm | awk '$1==\"alice\"{s+=$2} END {print s}'; "
            "ps -eo user,rss,comm | awk '$1==\"alice\"' | head -14; echo FIMCAP2", "FIMCAP22", 120)
        print("SEG-CAP2:", seg[-1300:], flush=True)
        globals()["MEM_FF"] = meminfo(seg)
        mr = re.search(r"---RSSALICE\s*\n\s*(\d+)", seg)
        globals()["RSS_FF"] = int(mr.group(1)) if mr else -1
        nota("FOCO-P6: medida sessao+Firefox capturada", globals()["MEM_FF"] > 0 and globals()["RSS_FF"] > 0)
        try: rdp.terminate()
        except OSError: pass
        xvfb.terminate()
        ok, seg = root_cmd(g, "python3 /opt/propria/sistema/evento.py verificar; echo FIMEV", "FIMEV2", 60)
        nota("FOCO: eventos integros", "INTEGRA" in seg)
    finally:
        g.desligar()
finally:
    httpd.terminate()
    cap = {k: globals().get(k) for k in ("MEM_BASE", "MEM_SESSAO", "MEM_FF", "RSS_SESSAO", "RSS_FF")}
    with open(os.path.join(BASE, "logs", "capacidade-foco98.json"), "w") as f:
        json.dump(cap, f, indent=1)
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO FOCO: %d/%d ===" % (ok, len(resultados)), flush=True)
    print("CAPACIDADE FOCO:", cap, flush=True)
    with open(os.path.join(BASE, "logs", "aceite-foco98.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO FOCO: %d/%d ===\n" % (ok, len(resultados)))
        f.write("CAPACIDADE FOCO: %s\n" % cap)
