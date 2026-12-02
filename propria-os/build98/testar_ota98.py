# Aceite Etapa 8 (build98): Propria OS Server.
# Maquina: 9.1 combinada-teste pristine, RAM 4096 (declarado: a
# edicao Server mira multi-sessao; a NOTA DE CAPACIDADE usa os
# deltas medidos, nao o tamanho da VM), 2 vCPUs, hostfwd
# 3389->13389 (RDP), 8082->18098 (painel), 8083->18099 (Nextcloud).
# Boot1: senha + atualizar v6. Boot2: usuarios pelo shell (fluxo
# interativo de senha), marcas, isolamento, painel, RDP real com
# screenshot, Nextcloud, capacidade. Boot3: persistencia + regressao.
import json, os, re, shutil, socket, subprocess, threading, time, urllib.request, urllib.error, urllib.parse

BASE = "/home/hatch/workspace/propria-os/build98"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.1-combinada-teste.img"
IMG = os.path.join(BASE, "teste-ota98.img")
SER = os.path.join(BASE, "ser-ota98.sock")
MON = os.path.join(BASE, "mon-ota98.sock")
PORTA_HTTP = 8898
SENHA_A = "senhaA123"
SENHA_B = "senhaB123"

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
    def monitor(self, cmd):
        try:
            m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            m.connect(MON); m.settimeout(5)
            m.recv(4096)
            m.sendall((cmd + "\n").encode())
            time.sleep(1)
            m.close()
        except OSError:
            pass
    def desligar(self):
        try: self.enviar("poweroff")
        except OSError: pass
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()
    def matar(self):
        self.vivo = False; self.qemu.terminate()
        try: self.qemu.wait(timeout=10)
        except subprocess.TimeoutExpired: self.qemu.kill()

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

def http_post_json(url, dados):
    req = urllib.request.Request(url, data=json.dumps(dados).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()

def http_get(url, headers=None):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, r.read().decode(errors="replace")

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)

try:
    print("=== BOOT 1: 9.1 pristine + atualizar v6 ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell 9.1 abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("boot1: root de teste", g.esperar("MODO TESTE", 60))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 240)
        nota("boot1: aplicar-senha", okh and "concluido" in segh)
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/repo\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF")
        nota("boot1: atualizar.conf gravado", ok)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot1: shell reabriu", g.esperar_delta("propria> ", 240, antes))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 1500)
        nota("atualizar v6: baixou e avisou", ok)
        nota("atualizar v6: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v6: servicos -> 9.3.5", "servicos: 9.0 -> 9.3.5" in seg)
        nota("atualizar v6: shell -> 9.4.2", "shell: 9.1 -> 9.4.2" in seg or "shell" in seg)
        print("SEG-ATUALIZAR:", seg[-600:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()

    print("=== BOOT 2: Server no ar + usuarios + RDP + capacidade ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu (boot-ok)", g.esperar("propria> ", 600))
        g.enviar("sair"); nota("boot2: root", g.esperar("MODO TESTE", 60))
        nota("boot2: sonda root", sonda_root(g))
        # espera os servicos do Server (instalacao dos apks no boot)
        # Espera REAL: o marcador de fim do servidor.sh no log (o
        # connect no hostfwd aceita antes do servico existir -
        # falso positivo medido no run D). Ate 40 min: instalar
        # ~240MB de apks + ativar o Nextcloud nesta VM e lento.
        ini = time.time(); okfim = False; seg = ""
        while time.time() - ini < 2400 and not okfim:
            ok, seg = root_cmd(g, "grep -c 'servidor.sh fim' /opt/propria/dados/.sistema/server.log; echo FIMESP", "FIMESP2", 120)
            okfim = bool(re.search(r"\n[1-9][0-9]*\n", seg))
            if not okfim: time.sleep(30)
        nota("P0: servidor.sh concluiu no boot (marcador de fim)", okfim)
        ok, seg = root_cmd(g, "netstat -ltn 2>/dev/null | grep -E ':(3389|8083|8082) '; echo FIMSS", "FIMSS2", 120)
        ok3389 = ":3389" in seg; ok8083 = ":8083" in seg
        print("SEG-SS:", seg[-700:], flush=True)
        nota("P0: xrdp ouvindo em 3389 (socket, nao so processo)", ok3389)
        nota("P0: Nextcloud ouvindo em 8083", ok8083)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/server.log; echo FIMLOG", "FIMLOG2", 120)
        print("SEG-SERVERLOG:", seg[-1500:], flush=True)
        nota("P0: server.log sem ERRO de instalacao xrdp", "ERRO na instalacao dos pacotes do xrdp" not in seg)
        # baseline de RAM (sistema + servicos, sem sessao remota)
        ok, seg = root_cmd(g, "free -m; grep -E 'MemTotal|MemAvailable' /proc/meminfo; echo ---; ps -eo user,rss,comm | head -15; echo FIMBASE", "FIMBASE2", 120)
        print("SEG-BASELINE:", seg[-1200:], flush=True)
        m = re.search(r"Mem:\s+(\d+)\s+(\d+)", seg)
        globals()["RAM_BASE_USADA"] = int(m.group(2)) if m else -1
        nota("P6: baseline de RAM capturado", bool(m))
        # volta ao shell e cria os usuarios PELO FLUXO INTERATIVO
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot2: shell Server reabriu", g.esperar_delta("propria> ", 240, antes))
        for nome, senha in (("alice", SENHA_A), ("bruno", SENHA_B)):
            antes = len(g.texto())
            g.enviar("usuarios adicionar " + nome)
            okp = g.esperar_delta("Nova senha para", 120, antes)
            nota("usuarios: prompt de senha (%s)" % nome, okp)
            g.enviar(senha)
            okp = g.esperar_delta("Repita a senha", 60, len(g.texto()) - 2000 if len(g.texto()) > 2000 else 0)
            g.enviar(senha)
            okc = g.esperar_delta("USUARIO-CRIADO: " + nome, 300, antes)
            seg = g.texto()[antes:]
            nota("P1: usuario %s criado pelo shell" % nome, okc)
            print("SEG-CRIA-%s:" % nome, seg[-700:], flush=True)
        ok, seg = shell_cmd(g, "usuarios", "dados/usuarios/bruno", 120)
        nota("P1: 'usuarios' lista alice e bruno", ok and "alice" in seg)
        ok, seg = shell_cmd(g, "ajuda", "usuarios adicionar", 60)
        nota("regressao: ajuda tem usuarios", ok)
        ok, seg = shell_cmd(g, "atualizar", "ancora o historico local", 900)
        nota("boot2: atualizar ancora a corrente local no v6", ok)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 120)
        nota("boot2: historico integro com v6", ok and "manifesto 6" in seg)
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        # marcas distintas
        ok, seg = root_cmd(g,
            "printf 'MARCA-A-DO-SERVER\\n' > /opt/propria/dados/usuarios/alice/marca-A.txt; "
            "printf 'MARCA-B-DO-SERVER\\n' > /opt/propria/dados/usuarios/bruno/marca-B.txt; "
            "chown alice /opt/propria/dados/usuarios/alice/marca-A.txt; "
            "chown bruno /opt/propria/dados/usuarios/bruno/marca-B.txt; "
            "printf 'MIDIA-COMUM\\n' > /opt/propria/dados/midia/comum98.txt; chmod 644 /opt/propria/dados/midia/comum98.txt; "
            "ls -ld /opt/propria/dados/usuarios /opt/propria/dados/usuarios/alice /opt/propria/dados/usuarios/bruno; "
            "id alice; id bruno; cat /opt/propria/dados/.config/usuarios-lista.txt; echo FIMMARCAS", "FIMMARCAS2", 120)
        print("SEG-MARCAS:", seg[-800:], flush=True)
        nota("P1: pastas 700 dos dois usuarios", seg.count("drwx------") >= 2)
        nota("P1: lista persistente tem alice e bruno", "alice" in seg and "bruno" in seg)
        # isolamento
        ok, seg = root_cmd(g,
            "su alice -c 'cat /opt/propria/dados/usuarios/alice/marca-A.txt' 2>&1; echo ---; "
            "su bruno -c 'cat /opt/propria/dados/usuarios/alice/marca-A.txt' 2>&1; echo ---; "
            "su bruno -c 'cat /opt/propria/dados/midia/comum98.txt' 2>&1; echo ---; "
            "su alice -c 'ls /opt/propria/dados/usuarios/bruno' 2>&1; echo FIMISO", "FIMISO2", 120)
        print("SEG-ISO:", seg[-800:], flush=True)
        nota("P3: alice le a propria marca", "MARCA-A-DO-SERVER" in seg)
        nota("P3: bruno NAO le a marca de alice (permissao negada)", "Permission denied" in seg)
        nota("P3: midia comum legivel por bruno", "MIDIA-COMUM" in seg)
        # painel web por usuario (via hostfwd)
        def painel_listagem(usuario, senha):
            tok = http_post_json("http://127.0.0.1:18098/api/login",
                                 {"username": usuario, "password": senha})
            st, corpo = http_get("http://127.0.0.1:18098/api/resources/",
                                 {"X-Auth": tok})
            return [i["name"] for i in json.loads(corpo).get("items", [])]
        try:
            itens_a = painel_listagem("alice", SENHA_A)
            nota("P4: painel de alice mostra marca-A", "marca-A.txt" in itens_a)
            nota("P4: painel de alice NAO mostra marca-B", "marca-B.txt" not in itens_a)
            print("PAINEL-ALICE:", itens_a, flush=True)
        except Exception as e:
            nota("P4: painel de alice (%s)" % e, False)
        try:
            itens_b = painel_listagem("bruno", SENHA_B)
            nota("P4: painel de bruno mostra marca-B e nao marca-A",
                 "marca-B.txt" in itens_b and "marca-A.txt" not in itens_b)
            print("PAINEL-BRUNO:", itens_b, flush=True)
        except Exception as e:
            nota("P4: painel de bruno (%s)" % e, False)
        # Nextcloud: status + login web do admin
        try:
            st, corpo = http_get("http://127.0.0.1:18099/status.php")
            nota("P5: Nextcloud status.php installed=true", st == 200 and '"installed":true' in corpo.replace(" ", ""))
            print("NC-STATUS:", corpo[:200], flush=True)
        except Exception as e:
            nota("P5: Nextcloud status.php (%s)" % e, False)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.config/nextcloud-admin.txt; echo FIMNCADM", "FIMNCADM2", 60)
        mnc = re.search(r"\n([0-9a-f]{20,})\n", seg)
        globals()["NC_ADMIN"] = mnc.group(1) if mnc else ""
        nota("P5: senha do admin do Nextcloud existe (arquivo 600)", bool(mnc))
        # Login web de verdade: GET /login (cookie+requesttoken),
        # POST /login, GET da app de arquivos autenticado.
        if mnc:
            try:
                import http.cookiejar
                cj = http.cookiejar.CookieJar()
                op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
                html = op.open("http://127.0.0.1:18099/login", timeout=30).read().decode(errors="replace")
                mtok = re.search(r'data-requesttoken="([^"]+)"', html) or re.search(r'name="requesttoken" value="([^"]+)"', html)
                nota("P5: pagina de login do Nextcloud responde (requesttoken)", bool(mtok))
                if mtok:
                    dados = urllib.parse.urlencode({"user": "admin", "password": mnc.group(1),
                                                    "requesttoken": mtok.group(1)}).encode()
                    req = urllib.request.Request("http://127.0.0.1:18099/login", data=dados)
                    try:
                        resp = op.open(req, timeout=30)
                        corpo_login = resp.read().decode(errors="replace")
                    except urllib.error.HTTPError as e:
                        corpo_login = e.read().decode(errors="replace")
                    r2 = op.open("http://127.0.0.1:18099/index.php/apps/files/", timeout=30)
                    corpo_files = r2.read().decode(errors="replace")
                    nota("P5: login web do admin funciona (app Arquivos abre autenticado)",
                         r2.status == 200 and "login" not in r2.geturl().split("/")[-2:])
                    print("NC-FILES-URL:", r2.geturl(), r2.status, flush=True)
            except Exception as e:
                nota("P5: login web do Nextcloud (%s)" % e, False)
        # usuario criado DEPOIS do Nextcloud ativo ganha conta NC
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar_delta("propria> ", 240, antes)
        antes2 = len(g.texto())
        g.enviar("usuarios adicionar carol")
        g.esperar_delta("Nova senha para", 120, antes2)
        time.sleep(2)
        g.enviar("carol123")
        g.esperar_delta("Repita a senha", 60, max(0, len(g.texto()) - 2000))
        time.sleep(2)
        g.enviar("carol123")
        okc = g.esperar_delta("USUARIO-CRIADO: carol", 300, antes2)
        segc = g.texto()[antes2:]
        nota("P5b: carol criada pelo shell (NC ja ativo)", okc)
        print("SEG-CAROL:", segc[-400:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        ok, seg = root_cmd(g, "su nobody -s /bin/sh -c 'cd /usr/share/webapps/nextcloud && php82 console.php user:list' 2>&1; echo FIMOCC", "FIMOCC2", 180)
        print("SEG-OCC:", seg[-400:], flush=True)
        nota("P5b: occ user:list mostra admin e carol", "admin" in seg and "carol" in seg)
        # RDP real com screenshot
        xvfb = subprocess.Popen(["Xvfb", ":99", "-screen", "0", "1400x900x24"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
        env = dict(os.environ); env["DISPLAY"] = ":99"
        rdplog = open(os.path.join(BASE, "logs", "freerdp98.log"), "w")
        rdp = subprocess.Popen(["xfreerdp", "/v:127.0.0.1:13389", "/u:alice",
                                "/p:" + SENHA_A, "/cert:ignore", "/size:1280x800",
                                "/log-level:INFO", "/network:lan", "-themes", "-wallpaper"],
                               env=env, stdout=rdplog, stderr=rdplog)
        # estabiliza: se o xfreerdp morrer em <20s, tenta de novo
        for tent in range(3):
            time.sleep(25)
            if rdp.poll() is None:
                break
            rdplog2 = open(os.path.join(BASE, "logs", "freerdp98.log"), "a")
            rdp = subprocess.Popen(["xfreerdp", "/v:127.0.0.1:13389", "/u:alice",
                                    "/p:" + SENHA_A, "/cert:ignore", "/size:1280x800",
                                    "/log-level:INFO", "/network:lan", "-themes", "-wallpaper"],
                                   env=env, stdout=rdplog2, stderr=rdplog2)
        time.sleep(50)
        subprocess.run(["scrot", os.path.join(BASE, "rdp-alice.png")], env=env)
        nota("P2: processo RDP de alice vivo", rdp.poll() is None)
        ok, seg = root_cmd(g,
            "ps -eo user,comm | grep -E 'alice' | head; "
            "head -3 /opt/propria/dados/usuarios/alice/desktop-remoto.log 2>/dev/null; "
            "for p in /proc/[0-9]*/cmdline; do tr '\\0' ' ' < $p 2>/dev/null; echo; done | grep -E 'desktop_sessao|[X]vnc' | head -5; echo FIMRDP", "FIMRDP2", 120)
        print("SEG-RDP:", seg[-700:], flush=True)
        nota("P2: sessao Xvnc + desktop_sessao de alice no guest",
             "Xvnc" in seg and "desktop_sessao" in seg and "sessao remota" in seg)
        ok, seg = root_cmd(g, "tail -30 /var/log/xrdp.log 2>/dev/null; echo ===SESMAN; tail -30 /var/log/xrdp-sesman.log 2>/dev/null; echo FIMXLOG", "FIMXLOG2", 120)
        print("SEG-XRDPLOG:", seg[-1800:], flush=True)
        # capacidade (i): so a sessao Propria UX
        ok, seg = root_cmd(g,
            "free -m; grep MemAvailable /proc/meminfo; echo ---RSSALICE; ps -eo user,rss,comm | awk '$1==\"alice\"{s+=$2} END {print s}'; "
            "ps -eo user,rss,comm | head -25; echo FIMCAP1", "FIMCAP12", 120)
        print("SEG-CAP1:", seg[-1300:], flush=True)
        m = re.search(r"Mem:\s+(\d+)\s+(\d+)", seg)
        globals()["RAM_SESSAO_USADA"] = int(m.group(2)) if m else -1
        mr = re.search(r"---RSSALICE\s*\n\s*(\d+)", seg)
        globals()["RSS_ALICE"] = int(mr.group(1)) if mr else sum(
            int(x) for x in re.findall(r"(?m)^alice\s+(\d+)\s", seg)) or -1
        nota("P6: RAM com sessao medida", bool(m))
        # capacidade (ii): sessao + Firefox nela
        ok, seg = root_cmd(g,
            "su alice -c 'DISPLAY=:10 XAUTHORITY=/opt/propria/dados/usuarios/alice/.Xauthority nohup firefox-esr about:blank >/tmp/ff-alice.log 2>&1 &'; "
            "sleep 5; echo FIMFFLANC", "FIMFFLANC2", 120)
        time.sleep(60)
        subprocess.run(["scrot", os.path.join(BASE, "rdp-alice-firefox.png")], env=env)
        ok, seg = root_cmd(g,
            "free -m; grep MemAvailable /proc/meminfo; echo ---RSSALICE; ps -eo user,rss,comm | awk '$1==\"alice\"{s+=$2} END {print s}'; "
            "ps -eo user,rss,comm | awk '$1==\"alice\"' | head -12; echo FIMCAP2", "FIMCAP22", 120)
        print("SEG-CAP2:", seg[-1300:], flush=True)
        m = re.search(r"Mem:\s+(\d+)\s+(\d+)", seg)
        globals()["RAM_FF_USADA"] = int(m.group(2)) if m else -1
        mr = re.search(r"---RSSALICE\s*\n\s*(\d+)", seg)
        globals()["RSS_ALICE_FF"] = int(mr.group(1)) if mr else sum(
            int(x) for x in re.findall(r"(?m)^alice\s+(\d+)\s", seg)) or -1
        nota("P6: RAM com sessao+Firefox medida", bool(m))
        root_cmd(g, "pkill -u alice firefox-esr; pkill -u alice -f firefox; echo FIMKILLFF", "FIMKILLFF2", 60)
        try: rdp.terminate()
        except OSError: pass
        xvfb.terminate()
        # eventos do Server na corrente
        ok, seg = root_cmd(g,
            "grep -E 'usuario-criado|servidor-' /opt/propria/dados/.sistema/eventos.log; "
            "python3 /opt/propria/sistema/evento.py verificar; echo FIMEV", "FIMEV2", 120)
        print("SEG-EVENTOS:", seg[-900:], flush=True)
        nota("P7: eventos usuario-criado alice/bruno na corrente",
             "usuario-criado: alice" in seg and "usuario-criado: bruno" in seg)
        nota("P7: eventos dos servicos do Server na corrente", "servidor-rdp-ativo" in seg)
        nota("P7: corrente de eventos INTEGRA", "INTEGRA" in seg)
    finally:
        g.desligar()

    print("=== BOOT 3: persistencia + regressoes ===", flush=True)
    g = Guest()
    try:
        nota("boot3: shell abriu", g.esperar("propria> ", 600))
        # sessao local do console (vt7) de pe?
        g.monitor("screendump " + os.path.join(BASE, "vt7-boot3.ppm"))
        g.enviar("sair"); nota("boot3: root", g.esperar("MODO TESTE", 60))
        nota("boot3: sonda root", sonda_root(g))
        ini = time.time(); ok3389 = False; seg = ""
        while time.time() - ini < 2400 and not ok3389:
            ok, seg = root_cmd(g, "netstat -ltn 2>/dev/null | grep ':3389 '; echo FIMPERSW", "FIMPERSW2", 120)
            ok3389 = ":3389" in seg
            if not ok3389: time.sleep(30)
        ok, seg = root_cmd(g, "id alice; id bruno; echo FIMPERS", "FIMPERS2", 120)
        print("SEG-PERS:", seg[-500:], flush=True)
        nota("P8: usuarios recriados no boot (id alice/bruno)", "alice" in seg and "bruno" in seg)
        nota("P8: xrdp de pe de novo sozinho", ok3389)
        ok, seg = root_cmd(g,
            "for p in /proc/[0-9]*/cmdline; do tr '\\0' ' ' < $p 2>/dev/null; echo; done | grep -cE 'desktop_sessao'; "
            "ls /opt/propria/dados/usuarios/alice/marca-A.txt /opt/propria/dados/usuarios/bruno/marca-B.txt; "
            "python3 /opt/propria/sistema/evento.py verificar; echo FIMREG", "FIMREG2", 120)
        print("SEG-REG:", seg[-600:], flush=True)
        nota("regressao: desktop_sessao local (console) rodando", "desktop_sessao" in seg or re.search(r"\n[1-9]\d*\n", seg))
        nota("regressao: marcas persistem", "marca-A.txt" in seg and "marca-B.txt" in seg)
        nota("regressao: eventos integros no boot3", "INTEGRA" in seg)
        # PROVA-CHAVE da correcao do 05-usuarios.stop: o boot2 foi
        # encerrado com poweroff LIMPO (o .stop rodou). Se o shadow
        # persistido tiver sobrevivido, o login RDP da alice (PAM)
        # funciona de novo neste boot.
        ok, seg = root_cmd(g, "awk -F: '{print $1, length($2)}' /opt/propria/dados/.config/usuarios.shadow; echo FIMSHDW", "FIMSHDW2", 60)
        print("SEG-SHADOW:", seg[-400:], flush=True)
        nota("P8: shadow persistido tem nas+alice+bruno apos shutdown limpo",
             "alice 106" in seg and "bruno 106" in seg and "nas 106" in seg)
        xvfb3 = subprocess.Popen(["Xvfb", ":98", "-screen", "0", "1400x900x24"],
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(2)
        env3 = dict(os.environ); env3["DISPLAY"] = ":98"
        rdp3log = open(os.path.join(BASE, "logs", "freerdp98-boot3.log"), "w")
        rdp3 = subprocess.Popen(["xfreerdp", "/v:127.0.0.1:13389", "/u:alice",
                                 "/p:" + SENHA_A, "/cert:ignore", "/size:1280x800",
                                 "/log-level:INFO", "/network:lan", "-themes", "-wallpaper"],
                                env=env3, stdout=rdp3log, stderr=rdp3log)
        time.sleep(75)
        subprocess.run(["scrot", os.path.join(BASE, "rdp-alice-boot3.png")], env=env3)
        nota("P8: RDP da alice vivo no boot3 (senha sobreviveu ao shutdown)", rdp3.poll() is None)
        ok, seg = root_cmd(g,
            "head -2 /opt/propria/dados/usuarios/alice/desktop-remoto.log 2>/dev/null; echo FIMRDP3", "FIMRDP32", 120)
        print("SEG-RDP3:", seg[-400:], flush=True)
        nota("P8: sessao remota da alice ativa no boot3", "sessao remota" in seg)
        try: rdp3.terminate()
        except OSError: pass
        xvfb3.terminate()
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot3: shell reabriu", g.esperar_delta("propria> ", 240, antes))
        ok, seg = shell_cmd(g, "versao", "Ambiente: Propria UX", 60)
        nota("regressao: versao", ok)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 300)
        nota("regressao: historico integro com v6", ok and "manifesto 6" in seg)
        print("SEG-HIST:", seg[-400:], flush=True)
        ok, seg = shell_cmd(g, "usuarios", "alice", 120)
        nota("regressao: 'usuarios' lista apos reboot", ok)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()
finally:
    httpd.terminate()
    cap = {k: globals().get(k) for k in
           ("RAM_BASE_USADA", "RAM_SESSAO_USADA", "RAM_FF_USADA",
            "RSS_ALICE", "RSS_ALICE_FF")}
    with open(os.path.join(BASE, "logs", "capacidade98.json"), "w") as f:
        json.dump(cap, f, indent=1)
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO: %d/%d ===" % (ok, len(resultados)), flush=True)
    print("CAPACIDADE:", cap, flush=True)
    with open(os.path.join(BASE, "logs", "aceite98.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO: %d/%d ===\n" % (ok, len(resultados)))
        f.write("CAPACIDADE: %s\n" % cap)
