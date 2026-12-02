import ftplib, json, os, shutil, socket, ssl, subprocess, threading, time, urllib.request

BASE = "/home/hatch/workspace/propria-os/build91"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.0-combinada-teste.img"
IMG = os.path.join(BASE, "teste-ota91.img")
SER = os.path.join(BASE, "ser-ota91.sock")
MON = os.path.join(BASE, "mon-ota91.sock")
PORTA_HTTP = 8891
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
            "-netdev", "user,id=n0,hostfwd=tcp::18082-:8082,"
                       "hostfwd=tcp::18443-:8443,hostfwd=tcp::18081-:8081",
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

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)

try:
    print("=== BOOT 1: assistente + atualizar (OTA 9.0.1/9.0.2) ===", flush=True)
    g = Guest()
    try:
        nota("boot 1: shell abriu (imagem combinada de teste)", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("boot 1: caiu para o root de teste", g.esperar("MODO TESTE", 60))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 180)
        nota("boot 1: hook aplicar-senha (senha dos servicos)", okh and "concluido" in segh)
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
        nota("atualizar: servicos 9.0 -> 9.0.1", "servicos: 9.0 -> 9.0.1" in seg)
        nota("atualizar: shell 9.0.1 -> 9.0.2", "shell: 9.0.1 -> 9.0.2" in seg)
        nota("atualizar: apps 9.0 -> 9.0.1", "apps: 9.0 -> 9.0.1" in seg)
        print("SEG-ATUALIZAR:", seg[-1200:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()

    print("=== BOOT 2: aplicacao + provas dos 4 itens ===", flush=True)
    g = Guest()
    try:
        nota("boot 2: shell abriu (componentes aplicados)", g.esperar("propria> ", 600))
        ok, seg = shell_cmd(g, "ajuda", "porta 8443", 60)
        nota("(ii/iii) ajuda nova: midia HTTPS 8443 + FTPS", ok and "FTPS (FTP com TLS)" in seg)
        ok, seg = shell_cmd(g, "discos", "sda", 120)
        nota("(ii) discos lista particoes (sda)", ok)
        print("SEG-DISCOS:", seg[-700:], flush=True)
        ok, seg = shell_cmd(g, "backup", "Backup da configuracao salvo", 120)
        nota("(ii) backup concluiu com 'feito'", ok and "feito" in seg)
        ok, seg = shell_cmd(g, "vpn", "Sem conexao? Use o comando", 120)
        nota("(ii) vpn respondeu (estado tailscale)", ok)
        print("SEG-VPN:", seg[-500:], flush=True)
        ok, seg = shell_cmd(g, "conectar", "tailscale-login.txt", 120)
        nota("(ii) conectar iniciou o fluxo", ok and "iniciado" in seg)
        g.enviar("sair")
        nota("boot 2: root confirmado por sonda", sonda_root(g))
        time.sleep(8)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/ota.log; "
            "ls /opt/propria/dados/ | grep '^backup-'; "
            "test -f /opt/propria/dados/.config/tailscale-login.txt && echo LOGINARQ-OK; "
            "test -f /opt/propria/dados/.config/tls.pem && echo TLSARQ-OK; "
            "cat /opt/propria/dados/.sistema/componentes/servicos/versao.txt "
            "/opt/propria/dados/.sistema/componentes/shell/versao.txt "
            "/opt/propria/dados/.sistema/componentes/apps/versao.txt; "
            "grep -c 'sistema(' /opt/propria/sistema/propria_os.propria", "FIMROOT1", 120)
        nota("ota.log: 3 componentes aplicados",
             seg.count("componente aplicado:") >= 3)
        nota("(ii) backup-*.tar.gz criado em dados/", "\nbackup-" in seg and ".tar.gz" in seg)
        nota("(ii) conectar gravou tailscale-login.txt", "\nLOGINARQ-OK" in seg)
        nota("(iii) certificado tls.pem gerado no disco de dados", "\nTLSARQ-OK" in seg)
        nota("versoes ativas 9.0.1/9.0.2/9.0.1 no disco",
             "\n9.0.1\n9.0.2\n9.0.1" in seg.replace("\r", ""))
        nota("(ii) grep sistema( no shell ativo = 0",
             "\n0\n" in seg.replace("\r", ""))
        print("SEG-ROOT1:", seg[-1500:], flush=True)
        ok, seg = root_cmd(g, "netstat -tln | grep -E ':(21|8081|8082|8443) '", "FIMSS", 60)
        print("SEG-SS:", seg[-800:], flush=True)
        nota("(iii) 8443 (stunnel) ouvindo", ":8443" in seg)
        nota("(iii) 8081 so em 127.0.0.1", "127.0.0.1:8081" in seg)
        nota("(iii) FTPS 21 ouvindo", ":21" in seg)
        # HTTPS da midia a partir do guest (localhost via stunnel)
        ok, seg = root_cmd(g, "python3 -c \"import ssl,urllib.request; "
            "c=ssl._create_unverified_context(); "
            "r=urllib.request.urlopen('https://127.0.0.1:8443/leia-me.txt',context=c,timeout=15); "
            "print('HTTPS-STATUS', r.status); print(r.read().decode()[:60])\"", "FIMHTTPS", 120)
        nota("(iii) HTTPS 8443 serve a midia (200 + leia-me)", ok and "HTTPS-STATUS 200" in seg)
        print("SEG-HTTPS:", seg[-500:], flush=True)
        # FTPS + FTP puro recusado (script no guest)
        linhas_ft = [
            "from ftplib import FTP_TLS, FTP",
            "import ssl",
            "ctx = ssl._create_unverified_context()",
            "f = FTP_TLS(context=ctx); f.connect('127.0.0.1', 21, timeout=20)",
            "f.login('nas', '" + SENHA + "'); f.prot_p()",
            "print('FTPS-LIST', sorted(f.nlst()))",
            "try:",
            "    p = FTP(); p.connect('127.0.0.1', 21, timeout=15); p.login('nas', '" + SENHA + "')",
            "    print('PURO-LOGIN-OK')",
            "except Exception as e:",
            "    print('PURO-RECUSADO', e)",
        ]
        printf_cmd = "printf '%s\\n' " + " ".join('"%s"' % l for l in linhas_ft) + " > /tmp/ft.py"
        root_cmd(g, printf_cmd, "FIMFTW", 60)
        ok, seg = root_cmd(g, "python3 /tmp/ft.py", "FIMFT", 180)
        nota("(iii) FTPS login+LIST ok", ok and "FTPS-LIST" in seg and "midia" in seg)
        nota("(iii) FTP puro recusado", "PURO-RECUSADO" in seg and "PURO-LOGIN-OK" not in seg)
        print("SEG-FT:", seg[-700:], flush=True)
        # (i) painel: login host -> /api/resources da raiz
        for _ in range(12):
            try:
                req = urllib.request.Request("http://127.0.0.1:18082/api/login",
                    data=json.dumps({"username": "admin", "password": SENHA}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=10) as r:
                    token = r.read().decode(); break
            except Exception:
                token = None; time.sleep(5)
        nota("(i) painel: login admin ok", bool(token))
        if token:
            req = urllib.request.Request("http://127.0.0.1:18082/api/resources/",
                headers={"X-Auth": token})
            with urllib.request.urlopen(req, timeout=15) as r:
                raiz = json.loads(r.read().decode())
            nomes = [i["name"] for i in raiz.get("items", [])]
            print("PAINEL-RAIZ:", nomes, flush=True)
            nota("(i) painel raiz NAO contem .config", ".config" not in nomes)
            nota("(i) painel raiz NAO contem segredos (passdb/chaves)",
                 not any("passdb" in n or "tls.pem" in n or ".sistema" in n for n in nomes))
            nota("(i) painel raiz expoe midia/downloads (links)",
                 "midia" in nomes and "downloads" in nomes)
        # 8081 pela interface externa (hostfwd cai no IP LAN do guest)
        try:
            with urllib.request.urlopen("http://127.0.0.1:18081/leia-me.txt", timeout=8) as r:
                externo81 = r.status
        except Exception as e:
            externo81 = type(e).__name__
        nota("(iii) 8081 NAO responde pela interface externa", externo81 != 200)
        print("EXT8081:", externo81, flush=True)
        # HTTPS tambem pelo hostfwd (interface externa, LAN)
        try:
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen("https://127.0.0.1:18443/leia-me.txt", context=ctx, timeout=15) as r:
                nota("(iii) HTTPS 8443 responde pela LAN (hostfwd)", r.status == 200)
        except Exception as e:
            nota("(iii) HTTPS 8443 responde pela LAN (hostfwd) - " + type(e).__name__, False)
    finally:
        g.desligar()
finally:
    httpd.terminate()

ok = sum(1 for _, r in resultados if r)
print(f"RESULTADO OTA91: {ok}/{len(resultados)}")
with open(os.path.join(BASE, "logs", "resultado-ota91.txt"), "w") as f:
    for n, r in resultados: f.write(("OK " if r else "FALHOU ") + n + "\n")
    f.write(f"RESULTADO OTA91: {ok}/{len(resultados)}\n")
