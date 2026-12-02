# Aceite build102 (v3): shell 9.5.1 (desligar/reiniciar) via OTA v8.
# ISO 9.1 de producao (-cdrom) + disco fixture PROPRIA_DADOS semeado
# (atualizar.conf -> repo http local :8903, senha-definida, manifesto
# v7 guardado + indice = estado "sistema no v7").
# NOTA DE AMBIENTE: nesta celula o ISOLINUX le a config mas nao dispara
# o TIMEOUT (fica no prompt 'boot:'); o driver digita o rotulo 'lts'
# via sendkey (monitor) ate o prompt serial aparecer.
# Boot1: shell da imagem 'atualizar' contra repo v7 (= build100/repo).
# Troca (host): srv2/repo vira v8. Boot2: historico integro, atualizar
# confere assinatura + corrente e baixa SO o shell 9.5.1.
# Boot3: ajuda/regressoes; 'reiniciar' reinicia (prompt volta, QEMU
# vivo, sem -no-reboot); 'desligar' encerra o QEMU.
import os, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build102"
ISO = "/home/hatch/workspace/propria-os/propria-os-9.1.iso"
DADOS = os.path.join(BASE, "dados-951.img")
SER = os.path.join(BASE, "ser-102c.sock")
MON = os.path.join(BASE, "mon-102c.sock")
PORTA_HTTP = 8903
RES = os.path.join(BASE, "logs", "aceite102.log")

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    linha = ("OK: " if ok else "FALHOU: ") + nome
    print(linha, flush=True)
    with open(RES, "a") as f: f.write(linha + "\n")

def mon_cmd(cmd, espera=0.4):
    try:
        m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        m.connect(MON); m.settimeout(3)
        m.sendall((cmd + "\n").encode()); time.sleep(espera); m.close()
    except OSError: pass

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "2048",
            "-cdrom", ISO, "-hdb", DADOS,
            "-boot", "order=d", "-display", "none",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0",
            "-device", "e1000,netdev=n0",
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
        # ISOLINUX parado no prompt: digita o rotulo 'lts' ate o shell abrir.
        time.sleep(20)
        while self.vivo and self.qemu.poll() is None:
            if "propria> " in self.texto(): return
            for k in ("l", "t", "s"):
                mon_cmd("sendkey " + k, 0.25)
            mon_cmd("sendkey ret", 0.5)
            for _ in range(90):
                if not self.vivo or "propria> " in self.texto(): return
                time.sleep(1)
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
        self.vivo = False; self.qemu.kill()

def shell_cmd(g, cmd, trecho, timeout=120):
    antes = len(g.texto())
    if not g.enviar(cmd): return False, ""
    ok = g.esperar_delta(trecho, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

if os.path.exists(RES): os.remove(RES)
httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"],
                         cwd=os.path.join(BASE, "srv2"),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    print("=== BOOT 1: ISO 9.1 -> atualizar v7 ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell da imagem abriu", g.esperar("propria> ", 1500))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 1500)
        nota("atualizar v7: baixou e avisou", ok)
        nota("atualizar v7: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v7: shell -> 9.5.0", "-> 9.5.0" in seg)
        nota("atualizar v7: servicos -> 9.4.0", "-> 9.4.0" in seg)
        print("SEG-ATUALIZAR-V7:", seg[-600:], flush=True)
    finally:
        g.desligar_forcado()
    nota("boot1: VM desligou", g.qemu.poll() is not None)

    repo = os.path.join(BASE, "srv2", "repo")
    shutil.copyfile(os.path.join(BASE, "repo", "manifesto.json"), os.path.join(repo, "manifesto.json"))
    shutil.copyfile(os.path.join(BASE, "repo", "manifesto.json.sig"), os.path.join(repo, "manifesto.json.sig"))
    shutil.copyfile(os.path.join(BASE, "repo", "shell-9.5.1.tar.gz"), os.path.join(repo, "shell-9.5.1.tar.gz"))
    antigo = os.path.join(repo, "shell-9.5.0.tar.gz")
    if os.path.exists(antigo): os.remove(antigo)
    print("=== repo trocado para v8 ===", flush=True)

    print("=== BOOT 2: v7 aplicado -> atualizar v8 (so shell) ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu (v7 aplicado, boot-ok)", g.esperar("propria> ", 1500))
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 180)
        nota("boot2: historico pre-v8 integro (ancora v7)", ok and "manifesto 7" in seg)
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 900)
        nota("atualizar v8: baixou e avisou", ok)
        nota("atualizar v8: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v8: corrente conferida (anterior=v7)", "encadeamento conferido" in seg)
        nota("atualizar v8: SO o shell mudou (9.5.0 -> 9.5.1)",
             "shell: 9.5.0 -> 9.5.1" in seg and "-> 9.4.0" not in seg
             and "-> 9.3.1" not in seg and "-> 9.2.2" not in seg)
        nota("atualizar v8: plano lista so 'shell 9.5.1'", "- shell 9.5.1" in seg)
        print("SEG-ATUALIZAR-V8:", seg[-700:], flush=True)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 180)
        nota("boot2: historico 7+8 integro", ok and "manifesto 7" in seg and "manifesto 8" in seg)
        print("SEG-HIST8:", seg[-400:], flush=True)
    finally:
        g.desligar_forcado()
    nota("boot2: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 3: shell 9.5.1 - ajuda, regressao, reiniciar, desligar ===", flush=True)
    g = Guest()
    try:
        nota("boot3: shell abriu (9.5.1 aplicado, boot-ok)", g.esperar("propria> ", 1500))
        ok, seg = shell_cmd(g, "versao", "Propria OS 9.1", 120)
        nota("regressao: versao responde", ok)
        ok, seg = shell_cmd(g, "ajuda", "reiniciar - reinicia a maquina", 120)
        nota("ajuda: lista reiniciar", ok)
        nota("ajuda: lista desligar", "desligar  - desliga a maquina" in seg)
        ok, seg = shell_cmd(g, "agora", "20", 120)
        nota("regressao: agora responde", ok)
        antes = len(g.texto())
        g.enviar("reiniciar")
        okmsg = g.esperar_delta("Reiniciando o Propria OS...", 120, antes)
        nota("reiniciar: mensagem do shell", okmsg)
        okboot = g.esperar_delta("propria> ", 1500, antes)
        nota("reiniciar: a VM reiniciou de verdade (prompt voltou)", okboot)
        nota("reiniciar: processo QEMU segue vivo", g.qemu.poll() is None)
        ok, seg = shell_cmd(g, "versao", "Propria OS 9.1", 120)
        nota("pos-reiniciar: shell responde (versao)", ok)
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 120, antes)
        nota("desligar: mensagem do shell", okmsg)
        nota("desligar: a VM desligou de verdade (QEMU encerrou)", g.aguardar_saida(240))
        g.vivo = False
    finally:
        if g.qemu.poll() is None:
            g.vivo = False; g.qemu.kill()
finally:
    httpd.terminate()
    ok = sum(1 for _n, o in resultados if o)
    linha = "=== RESULTADO: %d/%d ===" % (ok, len(resultados))
    print(linha, flush=True)
    with open(RES, "a") as f: f.write(linha + "\n")
