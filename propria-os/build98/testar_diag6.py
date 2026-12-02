# Verificacao final (build98): sobre o disco do run F (alice e
# bruno criados, Nextcloud ativado, servicos 9.3.3 ativo):
#   boot A: atualizar -> servicos 9.3.4 (correcao do nginx)
#   boot B: NC web (status + login admin), carol + conta NC,
#           RDP da alice com screenshot, capacidade (3 medidas)
#   boot C: regressoes pos-reboot (persistencia, xrdp, eventos)
import json, os, re, shutil, socket, subprocess, threading, time, urllib.request, urllib.error, urllib.parse

BASE = "/home/hatch/workspace/propria-os/build98"
ORIG = os.path.join(BASE, "teste-diag5.img")
IMG = os.path.join(BASE, "teste-diag6.img")
SER = os.path.join(BASE, "ser-diag6.sock")
MON = os.path.join(BASE, "mon-diag6.sock")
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

def criar_inline(g, nome, senha):
    antes = len(g.texto())
    g.enviar("usuarios adicionar " + nome)
    g.esperar_delta("Nova senha para", 120, antes)
    time.sleep(2)
    g.enviar(senha)
    g.esperar_delta("Repita a senha", 60, max(0, len(g.texto()) - 2000))
    time.sleep(2)
    g.enviar(senha)
    okc = g.esperar_delta("USUARIO-CRIADO: " + nome, 300, antes)
    return okc, g.texto()[antes:]

try:
    print("=== DIAG6 BOOT 1: injeta 9.3.9 ===", flush=True)
    g = Guest()
    try:
        abrir_root(g, "boot1")
        ok, seg = root_cmd(g,
            "cd /opt/propria/dados/.sistema/componentes/servicos/opt/propria/sistema/server && "
            "wget -q http://10.0.2.2:8898/componentes/servicos/opt/propria/sistema/server/servidor.sh -O servidor.sh && "
            "wget -q http://10.0.2.2:8898/componentes/servicos/opt/propria/sistema/server/nextcloud-setup.sh -O nextcloud-setup.sh && "
            "grep -c 'var/lib/nextcloud' servidor.sh nextcloud-setup.sh; echo FIMINJ", "FIMINJ2", 120)
        print("SEG-INJ:", seg[-300:], flush=True)
        root_cmd(g, "sync", "FIMS", 30)
    finally:
        g.desligar()
    print("=== DIAG6 BOOT 2: Nextcloud web + occ + duda ===", flush=True)
    g = Guest()
    try:
        abrir_root(g, "boot2")
        n0 = contar_fim(g); print("fim pre:", n0, flush=True)
        nota("boot2: servidor.sh concluiu", esperar_fim(g, n0 + 1))
        ok, seg = root_cmd(g, "netstat -ltn 2>/dev/null | grep -E ':(8083|9000) '; grep -c instanceid /opt/propria/dados/.sistema/nextcloud/config/config.php; ls /opt/propria/dados/.sistema/nextcloud/data | head -5; echo FIMNC", "FIMNC2", 120)
        print("SEG-NC:", seg[-700:], flush=True)
        nota("boot2: 8083 ouvindo e config com instanceid", ":8083" in seg)
        try:
            with urllib.request.urlopen("http://127.0.0.1:18099/status.php", timeout=30) as r:
                corpo = r.read().decode(errors="replace")
            nota("DIAG6-P5: status.php installed=true", '"installed":true' in corpo.replace(" ", ""))
            print("NC-STATUS:", corpo[:200], flush=True)
        except Exception as e:
            nota("DIAG6-P5: status.php (%s)" % e, False)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.config/nextcloud-admin.txt; echo FIMNCADM", "FIMNCADM2", 60)
        mnc = re.search(r"\n([0-9a-f]{20,})\n", seg)
        nota("DIAG6-P5: admin NC existe", bool(mnc))
        if mnc:
            try:
                import http.cookiejar
                cj = http.cookiejar.CookieJar()
                op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
                html = op.open("http://127.0.0.1:18099/login", timeout=30).read().decode(errors="replace")
                mtok = re.search(r'data-requesttoken="([^"]+)"', html) or re.search(r'name="requesttoken" value="([^"]+)"', html)
                nota("DIAG6-P5: /login responde com requesttoken", bool(mtok))
                if mtok:
                    dados = urllib.parse.urlencode({"user": "admin", "password": mnc.group(1),
                                                    "requesttoken": mtok.group(1)}).encode()
                    req = urllib.request.Request("http://127.0.0.1:18099/login", data=dados)
                    try: op.open(req, timeout=30).read()
                    except urllib.error.HTTPError as e: e.read()
                    r2 = op.open("http://127.0.0.1:18099/index.php/apps/files/", timeout=30)
                    nota("DIAG6-P5: login web do admin abre Arquivos autenticado",
                         r2.status == 200 and "/login" not in r2.geturl())
                    print("NC-FILES:", r2.geturl(), r2.status, flush=True)
            except Exception as e:
                nota("DIAG6-P5: login web (%s)" % e, False)
        abrir_shell(g, "boot2")
        okc, segc = criar_inline(g, "duda", "duda123")
        nota("DIAG6-P5b: duda criada pelo shell (NC ativo)", okc)
        print("SEG-DUDA:", segc[-400:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        ok, seg = root_cmd(g, "su nobody -s /bin/sh -c 'cd /usr/share/webapps/nextcloud && php82 console.php user:list' 2>&1; echo FIMOCC", "FIMOCC2", 180)
        print("SEG-OCC:", seg[-500:], flush=True)
        nota("DIAG6-P5b: occ user:list mostra admin e duda", "admin" in seg and "duda" in seg)
        ok, seg = root_cmd(g, "python3 /opt/propria/sistema/evento.py verificar; echo FIMEV", "FIMEV2", 60)
        nota("DIAG6: eventos integros", "INTEGRA" in seg)
    finally:
        g.desligar()
finally:
    httpd.terminate()
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO DIAG6: %d/%d ===" % (ok, len(resultados)), flush=True)
    with open(os.path.join(BASE, "logs", "aceite-diag6.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO DIAG6: %d/%d ===\n" % (ok, len(resultados)))
