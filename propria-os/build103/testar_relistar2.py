#!/usr/bin/env python3
# Re-prova build103: `wifi listar` A FRIO do shell 9.5.2 (build103,
# pacote reconstruido com a SEGUNDA correcao (re-emissao do scan, ate 3 tentativas)).
# ISO 9.1 de producao (-cdrom) + disco fixture PROPRIA_DADOS
# (fixture/dados-952.img: estado "sistema no v8").
# Repo de TESTE em build103/repo (manifesto v9 NOVO + shell-9.5.2
# NOVO sha 8020adc3...).
# Uso: python3 testar_relistar.py fase1 | fase2
#   fase1: boot1 - atualizar v8->v9 (so o shell, NOVO sha).
#   fase2: boot2 - `wifi listar` A FRIO, amostra 1 (UM listar, sem
#          retry, sem `wifi conectar` antes); `wifi conectar`
#          1x; reiniciar -> boot3 - `wifi listar` A FRIO, amostra 2
#          (antes de qualquer conectar); desligar; checagens de
#          disco no host via debugfs.
# Regras da celula: matar SO o proprio PID do QEMU (nunca pkill);
# ISOLINUX parado no prompt 'boot:' -> digita 'lts' via sendkey;
# marcadores com eco vazio antes; logs com flush a cada linha.
# A senha do AP de teste vive SO nesta constante e no rede.conf
# 0600 do guest + /tmp/ap.conf do AP: o driver NUNCA a imprime e
# os transcripts sao verificados contra ela no fim.
import os, re, socket, subprocess, sys, threading, time

BASE = "/home/hatch/workspace/propria-os/build103"
ISO = "/home/hatch/workspace/propria-os/propria-os-9.1.iso"
DADOS = os.path.join(BASE, "fixture", "dados-952.img")
SER = os.path.join(BASE, "ser-103.sock")
MON = os.path.join(BASE, "mon-103.sock")
RES = os.path.join(BASE, "logs", "aceite103-relistar2.log")
SHA_V8 = "aa36358b4c45e1e3232eb51e3ac4179d0b938878dc80f81760251cf91a72052e"
SHA_V9 = "489993ee492493f9165ab07afd817ccd13f03c86c00dbe41284c44dfe36e4535"
SHA_PKG = "aec928b33d256f08c20ca35c18a7e07457048a9d010e58e5d43f54f46a1b7222"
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

def executar_ate_prompt(g, cmd, timeout=300):
    # Envia o comando e espera o prompt seguinte voltar; devolve
    # (ok, segmento, duracao_s). Serve para comandos cuja saida
    # tem duas formas possiveis (ex.: listar com ou sem redes).
    base = g.texto().count("propria> ")
    antes = len(g.texto())
    t0 = time.time()
    if not g.enviar(cmd): return False, "", 0
    ini = time.time()
    while time.time() - ini < timeout:
        if g.texto().count("propria> ") >= base + 1:
            return True, g.texto()[antes:].replace("\r\n", "\n"), time.time() - t0
        if g.qemu.poll() is not None: return False, g.texto()[antes:], time.time() - t0
        time.sleep(0.5)
    return False, g.texto()[antes:].replace("\r\n", "\n"), time.time() - t0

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
    nota("%s: indice tem 8.json=sha-v8 e 9.json=sha-v9-NOVO" % tag,
         ("8.json=" + SHA_V8) in ind and ("9.json=" + SHA_V9) in ind)
    m9 = dbg("cat /.sistema/manifestos/9.json")
    nota("%s: 9.json traz o pacote shell NOVO sha aec928b3..." % tag, SHA_PKG in m9)
    ota = dbg("cat /.sistema/ota.log")
    print("OTA.LOG (%s):\n%s" % (tag, ota[-800:]), flush=True)
    ap = dbg("cat /.sistema/ap-boot.log")
    print("AP-BOOT.LOG (%s):\n%s" % (tag, ap[-600:]), flush=True)
    nota("%s: ap-boot.log existe (gancho rodou)" % tag, "AP-SETUP-FIM" in ap)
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
    for nome, txt in (("ota.log", dbg("cat /.sistema/ota.log")),
                      ("rede-boot.log", dbg("cat /.sistema/rede-boot.log")),
                      ("ap-boot.log", dbg("cat /.sistema/ap-boot.log"))):
        nota("%s: senha ausente de %s" % (tag, nome), SENHA not in txt)

def listar_frio(g, amostra):
    # UMA tentativa, sem retry: e a amostra a frio. Devolve True se
    # a RedeTeste apareceu.
    ok, seg, dur = executar_ate_prompt(g, "wifi listar", 300)
    print("SEG-LISTAR-FRIO-%s (%.0fs):\n%s" % (amostra, dur, seg[-600:]), flush=True)
    achou = ok and "RedeTeste" in seg
    nota("listar a frio %s: RedeTeste visivel" % amostra, achou,
         "duracao=%.0fs prompt_voltou=%s" % (dur, ok))
    if not achou:
        # Diagnostico extra (nao conta como amostra): status + novo
        # listar, para ver se o supplicant/scan se recupera.
        ok2, seg2 = shell_cmd(g, "wifi status", "Rede: ", 180)
        print("SEG-STATUS-POS-FALHA-%s:\n%s" % (amostra, seg2[-400:]), flush=True)
        ok3, seg3, dur3 = executar_ate_prompt(g, "wifi listar", 300)
        print("SEG-LISTAR-DIAG-%s (%.0fs):\n%s" % (amostra, dur3, seg3[-600:]), flush=True)
        nota("listar a frio %s: diagnostico extra listou RedeTeste" % amostra,
             ok3 and "RedeTeste" in seg3, "duracao=%.0fs" % dur3)
    return achou

def fase1():
    print("=== FASE 1 (boot1): shell 9.5.1 -> atualizar v8->v9 NOVO ===", flush=True)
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
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 180)
        nota("boot1: historico pre-v9 integro (manifesto 8)", ok and "manifesto 8" in seg)
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 1200)
        nota("atualizar v9-NOVO: baixou e avisou", ok)
        nota("atualizar v9-NOVO: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v9-NOVO: corrente conferida (anterior=v8)", "encadeamento conferido" in seg)
        nota("atualizar v9-NOVO: SO o shell mudou (9.5.1 -> 9.5.2)",
             "shell: 9.5.1 -> 9.5.2" in seg and "-> 9.4.0" not in seg
             and "-> 9.3.1" not in seg and "-> 9.2.2" not in seg
             and "-> 9.4 " not in seg)
        nota("atualizar v9-NOVO: plano lista so 'shell 9.5.2'", "- shell 9.5.2" in seg)
        print("SEG-ATUALIZAR-V9-NOVO:", seg[-900:], flush=True)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 180)
        nota("boot1: historico 8+9 integro", ok and "manifesto 8" in seg and "manifesto 9" in seg)
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 120, antes)
        nota("boot1: desligar: mensagem do shell", okmsg)
        nota("boot1: VM desligou (desligar do shell 9.5.1)", g.aguardar_saida(240))
        g.vivo = False
        salva_transcript(g, "transcript-fase1-relistar2.txt")
    finally:
        if g is not None and g.qemu.poll() is None:
            g.vivo = False; g.qemu.kill()
        h1.terminate(); h2.terminate()
    time.sleep(2)
    checagens_disco("pos-fase1", "9.5.1")  # 9.5.2 so aplica no boot2

def reiniciar_real(g, tag_boot):
    # Reiniciar DE VERDADE: conta prompts (relaunch=base+1,
    # boot real=base+2) e exige >60s entre eles.
    base = g.texto().count("propria> ")
    antes = len(g.texto())
    g.enviar("reiniciar")
    okmsg = g.esperar_delta("Reiniciando o Propria OS...", 120, antes)
    nota("%s: reiniciar: mensagem do shell" % tag_boot, okmsg)
    ini = time.time(); tempos = {}
    while time.time() - ini < 1500:
        c = g.texto().count("propria> ")
        for n in (base + 1, base + 2):
            if c >= n and n not in tempos: tempos[n] = time.time()
        if c >= base + 2: break
        if g.qemu.poll() is not None: break
        time.sleep(1)
    okboot = (base + 2) in tempos
    nota("%s: prompt do BOOT real voltou (nao so o relaunch)" % tag_boot, okboot)
    if okboot and (base + 1) in tempos and (base + 2) in tempos:
        delta = tempos[base + 2] - tempos[base + 1]
        nota("%s: reboot de verdade (boot %ds apos o relaunch)" % (tag_boot, int(delta)), delta > 60, "delta=%ds" % int(delta))
    nota("%s: processo QEMU segue vivo" % tag_boot, g.qemu.poll() is None)
    time.sleep(15)
    return okboot

def fase2():
    print("=== FASE 2 (boot2+boot3+boot4): listar A FRIO x3 + conectar 1x no fim ===", flush=True)
    h1 = httpd(8903, BASE)
    h2 = httpd(8899, "/home/hatch/workspace/propria-os/build101")
    time.sleep(1)
    g = None
    try:
        g = Guest()
        print("QEMU pid=%d" % g.pid, flush=True)
        nota("boot2: shell abriu (9.5.2 aplicado)", g.esperar("propria> ", 1500))
        ok, seg = shell_cmd(g, "ajuda", "wifi", 120)
        nota("boot2: ajuda lista wifi", ok and "wifi      - estado" in seg)
        ok, seg = shell_cmd(g, "wifi status", "Rede: sem conexao", 120)
        nota("boot2: wifi status sem rede (nada salvo)", ok)
        print("SEG-WIFISTATUS0:", seg[-300:], flush=True)
        # AMOSTRA 1 - a frio, sem nenhum `wifi conectar` antes.
        listar_frio(g, "amostra-1-boot2")
        # Reiniciar de verdade -> boot3, amostra 2 a frio.
        reiniciar_real(g, "boot3")
        listar_frio(g, "amostra-2-boot3")
        # Reiniciar de verdade -> boot4, amostra 3 a frio.
        reiniciar_real(g, "boot4")
        listar_frio(g, "amostra-3-boot4")
        # Re-cheque do conectar (1x), so agora, no boot4.
        antes = len(g.texto())
        g.enviar("wifi conectar RedeTeste")
        okp = g.esperar_delta("Senha da rede", 120, antes)
        nota("boot4: wifi conectar pede a senha (eco desligado)", okp)
        if okp:
            g.enviar(SENHA)
            okc = g.esperar_delta("Conectado na rede 'RedeTeste' - IP 192.168.77.", 240, antes)
            segc = g.texto()[antes:].replace("\r\n", "\n")
            nota("boot4: wifi conectar RedeTeste (IP 192.168.77.x)", okc)
            print("SEG-CONECTAR:", segc[-500:], flush=True)
        else:
            nota("boot4: wifi conectar RedeTeste (IP 192.168.77.x)", False)
        ok, seg = shell_cmd(g, "wifi status", "Rede: Wi-Fi RedeTeste (IP 192.168.77.", 120)
        nota("boot4: wifi status mostra Wi-Fi RedeTeste", ok)
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 120, antes)
        nota("boot4: desligar: mensagem do shell", okmsg)
        nota("boot4: desligar: a VM desligou de verdade (QEMU encerrou)", g.aguardar_saida(240))
        g.vivo = False
        pth = salva_transcript(g, "transcript-fase2-relistar2.txt")
        with open(pth) as f: txt = f.read()
        nota("fase2: senha ausente do transcript completo", SENHA not in txt)
    finally:
        if g is not None and g.qemu.poll() is None:
            g.vivo = False; g.qemu.kill()
        h1.terminate(); h2.terminate()
    time.sleep(2)
    checagens_disco("pos-fase2", "9.5.2")
    checagens_wifi_disco("pos-fase2")

if __name__ == "__main__":
    fase = sys.argv[1] if len(sys.argv) > 1 else "fase1"
    os.makedirs(os.path.join(BASE, "logs"), exist_ok=True)
    if fase == "fase1": fase1()
    elif fase == "fase2": fase2()
    else: print("uso: testar_relistar.py fase1|fase2", flush=True); sys.exit(2)
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO %s: %d/%d ===" % (fase, ok, len(resultados)), flush=True)
    with open(RES, "a") as f: f.write("=== RESULTADO %s: %d/%d ===\n" % (fase, ok, len(resultados)))
