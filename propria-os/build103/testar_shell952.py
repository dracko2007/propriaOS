#!/usr/bin/env python3
# Aceite build103: shell 9.5.2 (comando wifi) + OTA v8 -> v9.
# ISO 9.1 de producao (-cdrom) + disco fixture PROPRIA_DADOS semeado
# (fixture/dados-952.img: estado "sistema no v8", 5 componentes do
# v8, manifesto 8.json + indice, atualizar.conf -> repo :8903).
# Repo de TESTE em build103/repo (manifesto v9 + shell-9.5.2).
# Uso: python3 testar_shell952.py fase1 | fase2 | fase2b
#   fase1: boot1 - atualizar v8->v9 (so o shell), historico 8+9.
#   fase2: boot2 - shell 9.5.2, wifi contra o AP do gancho de boot
#          (40-midia.start do fixture), conectar; reiniciar ->
#          boot3 (com cabo) mostra a preferencia pelo cabo;
#          desligar; checagens de disco no host via debugfs.
#   fase2b: boot SEM cabo (sem -netdev/-device): o boot-apply do
#          shell reconecta o Wi-Fi salvo sozinho -> prova a
#          persistencia de ponta a ponta.
# LICAO (build103): no live ISO o iniciar.sh roda o shell EM LACO
# ("nao ha queda para shell root sem senha neste console") - o
# 'sair' apenas reinicia o shell. O "MODO TESTE" so existe na
# imagem combinada/instalada. Por isso NAO ha console root aqui:
# as checagens de disco sao feitas no host com debugfs DEPOIS do
# desligar limpo, e a rede e vista pelo comando 'rede' do shell.
# Regras da celula: matar SO o proprio PID do QEMU (nunca pkill);
# ISOLINUX parado no prompt 'boot:' -> digita 'lts' via sendkey
# (o digitador vigia o fim do texto por r"boot:\s*$"); marcadores
# com eco vazio antes; logs com flush a cada linha.
# A senha do AP de teste vive SO nesta constante e no rede.conf
# 0600 do guest + /tmp/ap.conf do AP: o driver NUNCA a imprime e
# os transcripts sao verificados contra ela no fim.
import os, re, socket, subprocess, sys, threading, time

BASE = "/home/hatch/workspace/propria-os/build103"
ISO = "/home/hatch/workspace/propria-os/propria-os-9.1.iso"
DADOS = os.path.join(BASE, "fixture", "dados-952.img")
SER = os.path.join(BASE, "ser-103.sock")
MON = os.path.join(BASE, "mon-103.sock")
RES = os.path.join(BASE, "logs", "aceite103.log")
SHA_V8 = "aa36358b4c45e1e3232eb51e3ac4179d0b938878dc80f81760251cf91a72052e"
SHA_V9 = "62e9c9f903fda5055fee8bcbcef02104aeee5b4315554d30de8552a55e747791"
SENHA = "senhaWifi123"

resultados = []
def nota(nome, ok, detalhe=""):
    resultados.append((nome, bool(ok)))
    linha = ("OK: " if ok else "FALHOU: ") + nome + ((" :: " + detalhe) if detalhe else "")
    print(linha, flush=True)
    with open(RES, "a") as f: f.write(linha + "\n")

def mon_cmd(cmd, espera=0.4):
    try:
        m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        m.connect(MON); m.settimeout(3)
        m.sendall((cmd + "\n").encode()); time.sleep(espera); m.close()
    except OSError: pass

class Guest:
    def __init__(self, no_net=False):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        args = ["/home/hatch/workspace/tools/qemu", "-m", "3072",
                "-cdrom", ISO, "-hdb", DADOS,
                "-boot", "order=d", "-display", "none",
                "-serial", f"unix:{SER},server,nowait",
                "-monitor", f"unix:{MON},server,nowait"]
        if not no_net:
            args += ["-netdev", "user,id=n0", "-device", "e1000,netdev=n0"]
        else:
            # Sem isto o QEMU cria um NIC padrao (user-net) sozinho
            # e o boot teria cabo de novo - foi o que invalidou a
            # primeira fase2b (eth0 10.0.2.15 "sem cabo").
            args += ["-nic", "none"]
        self.qemu = subprocess.Popen(args, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
        self.pid = self.qemu.pid
        self.sock = None
        for _ in range(100):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SER); s.settimeout(2); self.sock = s; break
            except OSError: time.sleep(0.2)
        if self.sock is None: raise RuntimeError("serial nao conectou")
        self.buf = []; self.lock = threading.Lock(); self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()
        threading.Thread(target=self._digitador, daemon=True).start()
    def _leitor(self):
        while self.vivo:
            try:
                b = self.sock.recv(4096)
                if not b: break
                with self.lock: self.buf.append(b.decode("utf-8", "replace"))
            except (socket.timeout, TimeoutError): continue
            except OSError: break
    def _digitador(self):
        # ISOLINUX parado no prompt: digita 'lts' quando o fim do
        # texto e exatamente o prompt 'boot:' (e nao ha shell no ar).
        # O padrao r"boot:\s*$" evita digitar no shell quando ele
        # imprime "...no proximo boot:".
        time.sleep(20)
        while self.vivo and self.qemu.poll() is None:
            tail = self.texto()[-3000:]
            if re.search(r"boot:\s*$", tail) and "propria> " not in tail[-500:]:
                for k in ("l", "t", "s"):
                    mon_cmd("sendkey " + k, 0.25)
                mon_cmd("sendkey ret", 0.5)
                time.sleep(5)
                continue
            time.sleep(5)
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
    def enviar(self, s):
        try: self.sock.sendall((s + "\n").encode()); return True
        except OSError: return False
    def aguardar_saida(self, timeout):
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < timeout: time.sleep(1)
        return self.qemu.poll() is not None
    def desligar_forcado(self):
        self.enviar("desligar")
        if self.aguardar_saida(120): self.vivo = False; return
        mon_cmd("system_powerdown", 1)
        if self.aguardar_saida(120): self.vivo = False; return
        self.vivo = False; self.qemu.kill()  # SO o nosso PID

def shell_cmd(g, cmd, trecho, timeout=120):
    antes = len(g.texto())
    if not g.enviar(cmd): return False, ""
    ok = g.esperar_delta(trecho, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def salva_transcript(g, nome):
    pth = os.path.join(BASE, "logs", nome)
    with open(pth, "w") as f: f.write(g.texto())
    print("transcript salvo: " + pth, flush=True)
    return pth

def httpd(porta, diretorio):
    return subprocess.Popen(["python3", "-m", "http.server", str(porta),
                             "--bind", "0.0.0.0"],
                            cwd=diretorio,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

# --- inspecao do fixture no host (QEMU desligado), via debugfs.
# NUNCA imprime o conteudo do rede.conf (tem a senha): so conta
# ocorrencias e le o modo.
def dbg(cmd):
    r = subprocess.run(["debugfs", "-R", cmd, DADOS],
                       capture_output=True, text=True, timeout=60)
    return r.stdout + r.stderr

def checagens_disco(tag, versao_esperada):
    print("=== CHECAGENS DE DISCO (%s) ===" % tag, flush=True)
    lst = dbg("ls -l /.sistema/componentes/shell")
    nota("%s: componentes/shell/versao.txt existe" % tag, "versao.txt" in lst)
    v = dbg("cat /.sistema/componentes/shell/versao.txt").strip().split("\n")[0]
    nota("%s: componentes/shell = %s" % (tag, versao_esperada), v == versao_esperada, "lido=%r" % v)
    man = dbg("ls -l /.sistema/manifestos")
    nota("%s: manifestos tem 8.json e 9.json" % tag, "8.json" in man and "9.json" in man)
    ind = dbg("cat /.sistema/manifestos/indice.txt")
    nota("%s: indice tem 8.json=sha-v8 e 9.json=sha-v9" % tag,
         ("8.json=" + SHA_V8) in ind and ("9.json=" + SHA_V9) in ind)
    ota = dbg("cat /.sistema/ota.log")
    print("OTA.LOG (%s):\n%s" % (tag, ota[-800:]), flush=True)
    ap = dbg("cat /.sistema/ap-boot.log")
    print("AP-BOOT.LOG (%s):\n%s" % (tag, ap[-600:]), flush=True)
    nota("%s: ap-boot.log existe (gancho rodou)" % tag, "AP-SETUP-FIM" in ap)
    pend = dbg("ls -l /.sistema/pendentes")
    print("PENDENTES (%s): %s" % (tag, pend.strip().replace("\n", " | ")), flush=True)
    rb = dbg("cat /.sistema/rede-boot.log")
    print("REDE-BOOT.LOG (%s):\n%s" % (tag, rb[-600:]), flush=True)
    return {"ota": ota, "ap": ap, "rede_boot": rb}

def checagens_wifi_disco(tag):
    st = dbg("stat /.config/rede.conf")
    m = re.search(r"Mode:\s*(\d+)", st)
    modo = m.group(1) if m else "?"
    nota("%s: rede.conf modo 600" % tag, modo == "0600", "modo=" + modo)
    n = subprocess.run("debugfs -R 'cat /.config/rede.conf' %s 2>/dev/null | grep -c '^wifi_ssid=RedeTeste$'" % DADOS,
                       shell=True, capture_output=True, text=True, timeout=60).stdout.strip()
    nota("%s: rede.conf tem wifi_ssid=RedeTeste" % tag, n == "1", "ocorrencias=" + n)
    st2 = dbg("stat /.sistema/.wifi-conectar.tmp")
    nota("%s: .wifi-conectar.tmp nao existe mais" % tag, "File not found by ext2_lookup" in st2)
    # A senha NUNCA pode estar nestes logs do guest.
    for nome, txt in (("ota.log", dbg("cat /.sistema/ota.log")),
                      ("rede-boot.log", dbg("cat /.sistema/rede-boot.log")),
                      ("ap-boot.log", dbg("cat /.sistema/ap-boot.log"))):
        nota("%s: senha ausente de %s" % (tag, nome), SENHA not in txt)

def fase1():
    print("=== FASE 1 (boot1): shell 9.5.1 -> atualizar v8->v9 ===", flush=True)
    if os.path.exists(RES): os.remove(RES)
    h1 = httpd(8903, BASE)
    h2 = httpd(8899, "/home/hatch/workspace/propria-os/build101")
    time.sleep(1)
    g = None
    try:
        g = Guest()
        print("QEMU pid=%d" % g.pid, flush=True)
        nota("boot1: shell 9.5.1 abriu", g.esperar("propria> ", 1500))
        ok, seg = shell_cmd(g, "ajuda", "reiniciar - reinicia a maquina", 120)
        nota("boot1: ajuda lista reiniciar (9.5.1)", ok)
        nota("boot1: ajuda NAO lista wifi (9.5.1 sem wifi)", "wifi      - estado" not in seg)
        ok, seg = shell_cmd(g, "rede", "10.0.2.", 120)
        nota("boot1: rede mostra IP do cabo QEMU (10.0.2.x)", ok)
        print("SEG-REDE-BOOT1:", seg[-300:], flush=True)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 180)
        nota("boot1: historico pre-v9 integro (manifesto 8)", ok and "manifesto 8" in seg)
        print("SEG-HIST8:", seg[-400:], flush=True)
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 1200)
        nota("atualizar v9: baixou e avisou", ok)
        nota("atualizar v9: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v9: corrente conferida (anterior=v8)", "encadeamento conferido" in seg)
        nota("atualizar v9: SO o shell mudou (9.5.1 -> 9.5.2)",
             "shell: 9.5.1 -> 9.5.2" in seg and "-> 9.4.0" not in seg
             and "-> 9.3.1" not in seg and "-> 9.2.2" not in seg
             and "-> 9.4 " not in seg)
        nota("atualizar v9: plano lista so 'shell 9.5.2'", "- shell 9.5.2" in seg)
        print("SEG-ATUALIZAR-V9:", seg[-900:], flush=True)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 180)
        nota("boot1: historico 8+9 integro", ok and "manifesto 8" in seg and "manifesto 9" in seg)
        print("SEG-HIST9:", seg[-400:], flush=True)
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 120, antes)
        nota("boot1: desligar: mensagem do shell", okmsg)
        nota("boot1: VM desligou (desligar do shell 9.5.1)", g.aguardar_saida(240))
        g.vivo = False
        salva_transcript(g, "transcript-fase1.txt")
    finally:
        if g is not None and g.qemu.poll() is None:
            g.vivo = False; g.qemu.kill()
        h1.terminate(); h2.terminate()
    time.sleep(2)
    checagens_disco("pos-fase1", "9.5.1")  # 9.5.2 so aplica no boot2

def fase2():
    print("=== FASE 2 (boot2+boot3): shell 9.5.2 + wifi + persistencia ===", flush=True)
    h1 = httpd(8903, BASE)
    h2 = httpd(8899, "/home/hatch/workspace/propria-os/build101")
    time.sleep(1)
    g = None
    try:
        g = Guest()
        print("QEMU pid=%d" % g.pid, flush=True)
        nota("boot2: shell abriu (9.5.2 aplicado, boot-ok)", g.esperar("propria> ", 1500))
        ok, seg = shell_cmd(g, "ajuda", "wifi", 120)
        nota("boot2: ajuda lista wifi", ok and "wifi      - estado" in seg)
        print("SEG-AJUDA:", seg[-700:], flush=True)
        ok, seg = shell_cmd(g, "wifi status", "Rede: sem conexao", 120)
        nota("boot2: wifi status sem rede (nada salvo)", ok)
        print("SEG-WIFISTATUS0:", seg[-300:], flush=True)
        scan_ok = False; seg_scan = ""
        for _ in range(3):
            ok, seg_scan = shell_cmd(g, "wifi listar", "Redes Wi-Fi visiveis", 240)
            if ok and "RedeTeste" in seg_scan: scan_ok = True; break
            time.sleep(5)
        nota("boot2: wifi listar mostra RedeTeste (AP do gancho no ar)", scan_ok)
        print("SEG-LISTAR:", seg_scan[-400:], flush=True)
        antes = len(g.texto())
        g.enviar("wifi conectar RedeTeste")
        okp = g.esperar_delta("Senha da rede", 120, antes)
        nota("boot2: wifi conectar pede a senha (eco desligado)", okp)
        if okp:
            g.enviar(SENHA)
            okc = g.esperar_delta("Conectado na rede 'RedeTeste' - IP 192.168.77.", 240, antes)
            segc = g.texto()[antes:].replace("\r\n", "\n")
            nota("boot2: wifi conectar RedeTeste (IP 192.168.77.x)", okc)
            print("SEG-CONECTAR:", segc[-500:], flush=True)
        else:
            nota("boot2: wifi conectar RedeTeste (IP 192.168.77.x)", False)
        ok, seg = shell_cmd(g, "wifi status", "Rede: Wi-Fi RedeTeste (IP 192.168.77.", 120)
        nota("boot2: wifi status mostra Wi-Fi RedeTeste", ok)
        print("SEG-WIFISTATUS1:", seg[-300:], flush=True)
        ok, seg = shell_cmd(g, "rede", "192.168.77.", 120)
        nota("boot2: rede mostra o IP Wi-Fi 192.168.77.x", ok)
        print("SEG-REDE-BOOT2:", seg[-300:], flush=True)
        # (f) persistencia com cabo: reiniciar e ver o wifi.
        antes = len(g.texto())
        g.enviar("reiniciar")
        okmsg = g.esperar_delta("Reiniciando o Propria OS...", 120, antes)
        nota("boot2: reiniciar: mensagem do shell", okmsg)
        okboot = g.esperar_delta("propria> ", 1500, antes)
        nota("boot2: reiniciar: a VM reiniciou (prompt voltou)", okboot)
        nota("boot2: reiniciar: processo QEMU segue vivo", g.qemu.poll() is None)
        time.sleep(30)  # boot-apply em segundo plano
        ok, seg = shell_cmd(g, "wifi status", "Rede: ", 180)
        print("SEG-WIFISTATUS-BOOT3:", seg[-400:], flush=True)
        persist_wifi = ok and "Rede: Wi-Fi RedeTeste (IP 192.168.77." in seg
        nota("boot3: wifi status conectado SEM conectar manual (com cabo)", persist_wifi)
        if not persist_wifi:
            print("NOTA: com o cabo ligado o rede.sh prefere o cabo (por desenho); a prova Wi-Fi pura e a fase2b (boot sem cabo).", flush=True)
        ok, seg = shell_cmd(g, "rede", "10.0.2.", 120)
        print("SEG-REDE-BOOT3:", seg[-300:], flush=True)
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 120, antes)
        nota("boot3: desligar: mensagem do shell", okmsg)
        nota("boot3: desligar: a VM desligou de verdade (QEMU encerrou)", g.aguardar_saida(240))
        g.vivo = False
        pth = salva_transcript(g, "transcript-fase2.txt")
        with open(pth) as f: txt = f.read()
        nota("fase2: senha ausente do transcript completo", SENHA not in txt)
    finally:
        if g is not None and g.qemu.poll() is None:
            g.vivo = False; g.qemu.kill()
        h1.terminate(); h2.terminate()
    time.sleep(2)
    checagens_disco("pos-fase2", "9.5.2")
    checagens_wifi_disco("pos-fase2")

def esperar_prompts(g, base, alvo, timeout):
    # Conta os prompts 'propria> ' no transcript acumulado. Apos
    # 'reiniciar': o relaunch do iniciar.sh (2s) e base+1 e o boot
    # real apos o reboot e base+2. Devolve (ok, {n: instante}).
    ini = time.time(); tempos = {}
    while time.time() - ini < timeout:
        c = g.texto().count("propria> ")
        for n in (base + 1, base + 2):
            if c >= n and n not in tempos: tempos[n] = time.time()
        if c >= alvo: return True, tempos
        if g.qemu.poll() is not None: return False, tempos
        time.sleep(1)
    return False, tempos

def wifi_listar_tentativas(g, tentativas=5, pausa=10):
    # O escanear espera 5s fixos pelos resultados; sob carga TCG o
    # scan pode levar mais - repete ate a rede aparecer.
    for k in range(tentativas):
        ok, seg = shell_cmd(g, "wifi listar", "Redes Wi-Fi visiveis", 240)
        if ok and "RedeTeste" in seg: return True, seg
        print("listar: tentativa %d sem RedeTeste; aguardando %ds" % (k + 1, pausa), flush=True)
        time.sleep(pausa)
    return False, seg

def wifi_status_ate(g, trecho, tentativas=4, pausa=20, timeout=180):
    # Repete o wifi status ate o trecho aparecer (o boot-apply em
    # segundo plano pode levar ~1 min para associar + DHCP).
    for k in range(tentativas):
        ok, seg = shell_cmd(g, "wifi status", "Rede: ", timeout)
        if trecho in seg: return True, seg
        print("wifi status: tentativa %d sem %r; aguardando %ds" % (k + 1, trecho, pausa), flush=True)
        time.sleep(pausa)
    return False, seg

def fase2r():
    # Re-prova, no fixture atual (rede.conf ja existe, shell 9.5.2
    # aplicado), os pontos que a fase2 mediu mal: listar, o
    # 'reiniciar' de verdade (espera pelo prompt do BOOT, nao do
    # relaunch de 2s do iniciar.sh) e o 'desligar' no boot3.
    print("=== FASE 2r (retry): listar + reiniciar de verdade + desligar ===", flush=True)
    h1 = httpd(8903, BASE)
    h2 = httpd(8899, "/home/hatch/workspace/propria-os/build101")
    time.sleep(1)
    g = None
    try:
        g = Guest()
        print("QEMU pid=%d" % g.pid, flush=True)
        nota("boot4: shell abriu (9.5.2)", g.esperar("propria> ", 1500))
        ok, seg = shell_cmd(g, "ajuda", "wifi", 120)
        nota("boot4: ajuda lista wifi", ok and "wifi      - estado" in seg)
        ok, seg = wifi_status_ate(g, "Rede: cabo (IP 10.0.2.")
        nota("boot4: wifi status mostra cabo (boot-apply preferiu o cabo)", ok)
        print("SEG-WIFISTATUS-BOOT4:", seg[-300:], flush=True)
        ok, seg = wifi_listar_tentativas(g, tentativas=2, pausa=10)
        nota("boot4: wifi listar mostra RedeTeste", ok)
        print("SEG-LISTAR-R:", seg[-400:], flush=True)
        antes = len(g.texto())
        g.enviar("wifi conectar RedeTeste")
        okp = g.esperar_delta("Senha da rede", 120, antes)
        nota("boot4: wifi conectar pede a senha (eco desligado)", okp)
        if okp:
            g.enviar(SENHA)
            okc = g.esperar_delta("Conectado na rede 'RedeTeste' - IP 192.168.77.", 240, antes)
            nota("boot4: wifi conectar RedeTeste (IP 192.168.77.x)", okc)
            print("SEG-CONECTAR-R:", g.texto()[antes:].replace("\r\n", "\n")[-500:], flush=True)
        else:
            nota("boot4: wifi conectar RedeTeste (IP 192.168.77.x)", False)
        ok, seg = shell_cmd(g, "wifi status", "Rede: Wi-Fi RedeTeste (IP 192.168.77.", 120)
        nota("boot4: wifi status mostra Wi-Fi RedeTeste", ok)
        # reiniciar DE VERDADE: conta prompts (relaunch=base+1,
        # boot real=base+2) e exige >60s entre eles.
        base = g.texto().count("propria> ")
        antes = len(g.texto())
        g.enviar("reiniciar")
        okmsg = g.esperar_delta("Reiniciando o Propria OS...", 120, antes)
        nota("boot4: reiniciar: mensagem do shell", okmsg)
        okboot, tempos = esperar_prompts(g, base, base + 2, 1500)
        nota("boot4: reiniciar: prompt do BOOT real voltou (nao so o relaunch)", okboot)
        if okboot and (base + 1) in tempos and (base + 2) in tempos:
            delta = tempos[base + 2] - tempos[base + 1]
            nota("boot4: reiniciar: reboot de verdade (boot %ds apos o relaunch)" % int(delta), delta > 60, "delta=%ds" % int(delta))
        nota("boot4: reiniciar: processo QEMU segue vivo", g.qemu.poll() is None)
        ok, seg = wifi_status_ate(g, "Rede: cabo (IP 10.0.2.")
        nota("boot5: wifi status mostra cabo (boot-apply, com cabo)", ok)
        print("SEG-WIFISTATUS-BOOT5:", seg[-300:], flush=True)
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 120, antes)
        nota("boot5: desligar: mensagem do shell", okmsg)
        nota("boot5: desligar: a VM desligou de verdade (QEMU encerrou)", g.aguardar_saida(240))
        g.vivo = False
        pth = salva_transcript(g, "transcript-fase2r.txt")
        with open(pth) as f: txt = f.read()
        nota("fase2r: senha ausente do transcript completo", SENHA not in txt)
    finally:
        if g is not None and g.qemu.poll() is None:
            g.vivo = False; g.qemu.kill()
        h1.terminate(); h2.terminate()
    time.sleep(2)
    d = checagens_disco("pos-fase2r", "9.5.2")
    checagens_wifi_disco("pos-fase2r")
    nota("pos-fase2r: rede-boot.log registra cabo (boot-apply do boot5)",
         "cabo (eth0): 10.0.2." in d["rede_boot"])

def fase2b():
    print("=== FASE 2b (boot sem cabo): persistencia Wi-Fi pura ===", flush=True)
    g = None
    try:
        g = Guest(no_net=True)
        print("QEMU pid=%d (sem rede cabeada)" % g.pid, flush=True)
        nota("boot-sem-cabo: shell abriu", g.esperar("propria> ", 1500))
        time.sleep(30)  # boot-apply (rede.sh aplicar) em segundo plano
        ok, seg = wifi_status_ate(g, "Rede: Wi-Fi RedeTeste (IP 192.168.77.")
        nota("boot-sem-cabo: wifi status conectado SEM conectar manual", ok)
        print("SEG-WIFISTATUS-SEMCABO:", seg[-400:], flush=True)
        ok, seg = shell_cmd(g, "rede", "192.168.77.", 120)
        nota("boot-sem-cabo: rede mostra wlan0 com 192.168.77.10 e NENHUM eth0",
             ok and "eth0:" not in seg and "inet 192.168.77.10" in seg)
        print("SEG-REDE-SEMCABO:", seg[-300:], flush=True)
        # Sonda do listar: com o cliente ja conectado (supplicant
        # aquecido), o scan lista a RedeTeste?
        ok, seg = shell_cmd(g, "wifi listar", "Redes Wi-Fi visiveis", 240)
        nota("boot-sem-cabo: wifi listar mostra RedeTeste (pos-conexao)", ok and "RedeTeste" in seg)
        print("SEG-LISTAR-SEMCABO:", seg[-400:], flush=True)
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 120, antes)
        nota("boot-sem-cabo: desligar: mensagem do shell", okmsg)
        nota("boot-sem-cabo: VM desligou", g.aguardar_saida(240))
        g.vivo = False
        pth = salva_transcript(g, "transcript-fase2b.txt")
        with open(pth) as f: txt = f.read()
        nota("fase2b: senha ausente do transcript completo", SENHA not in txt)
    finally:
        if g is not None and g.qemu.poll() is None:
            g.vivo = False; g.qemu.kill()
    time.sleep(2)
    d = checagens_disco("pos-fase2b", "9.5.2")
    nota("pos-fase2b: rede-boot.log registra Wi-Fi (boot-apply)",
         "Wi-Fi (RedeTeste)" in d["rede_boot"] or "wifi" in d["rede_boot"].lower())

if __name__ == "__main__":
    fase = sys.argv[1] if len(sys.argv) > 1 else "fase1"
    os.makedirs(os.path.join(BASE, "logs"), exist_ok=True)
    if fase == "fase1": fase1()
    elif fase == "fase2": fase2()
    elif fase == "fase2r": fase2r()
    elif fase == "fase2b": fase2b()
    else: print("uso: testar_shell952.py fase1|fase2|fase2r|fase2b", flush=True); sys.exit(2)
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO %s: %d/%d ===" % (fase, ok, len(resultados)), flush=True)
    with open(RES, "a") as f: f.write("=== RESULTADO %s: %d/%d ===\n" % (fase, ok, len(resultados)))
