# Aceite build102 (boot unico, RAM 3G): provas finais do shell 9.5.1.
# Reusa combinada-951.img (v7 aplicado; shell 9.5.1 ja' em componentes,
# baixado no run f). Com 2G de RAM o sombreamento (02-componentes)
# morria por ENOSPC no tmpfs ao copiar o servicos 9.4.0 (~267MB de
# apks) e o shell nunca era sombreado; com 3G a copia cabe.
# Fluxo: root confere o sombreamento (5 componentes, incl. shell
# 9.5.1); shell relancado = 9.5.1 (ajuda com reiniciar); historico
# vazio; atualizar @v7 ancora a corrente (sem baixar nada);
# historico v7 integro; repo vira v8; atualizar confere o
# encadeamento (anterior = sha do v7 guardado) e grava o 8.json;
# historico 7+8 integro; reiniciar de verdade; desligar de verdade.
import os, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build102"
IMG = os.path.join(BASE, "combinada-951.img")
SER = os.path.join(BASE, "ser-102g.sock")
MON = os.path.join(BASE, "mon-102g.sock")
PORTA_HTTP = 8903
RES = os.path.join(BASE, "logs", "aceite102g.log")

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
            "/home/hatch/workspace/tools/qemu", "-m", "3072",
            "-hda", IMG, "-boot", "order=c", "-display", "none",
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

def root_cmd(g, cmd, marcador, timeout=90):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def sonda_root(g, tentativas=4):
    for _ in range(tentativas):
        ok, _seg = root_cmd(g, "echo SONDA", "FIMSONDA", 30)
        if ok: return True
        time.sleep(3)
    return False

def shell_cmd(g, cmd, trecho, timeout=120):
    antes = len(g.texto())
    if not g.enviar(cmd): return False, ""
    ok = g.esperar_delta(trecho, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

if os.path.exists(RES): os.remove(RES)
repo = os.path.join(BASE, "srv2", "repo")
if os.path.isdir(repo): shutil.rmtree(repo)
shutil.copytree(os.path.join("/home/hatch/workspace/propria-os/build100", "repo"), repo)
httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"],
                         cwd=os.path.join(BASE, "srv2"),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    g = Guest()
    try:
        nota("bootG: shell abriu", g.esperar("propria> ", 1500))
        g.enviar("sair")
        nota("bootG: root de teste", g.esperar("MODO TESTE", 120))
        nota("bootG: sonda root", sonda_root(g))
        ok, seg = root_cmd(g, "grep sombreado /opt/propria/dados/.sistema/ota.log | tail -5", "FIMSOMB", 60)
        nota("sombreamento completo neste boot (5 componentes)",
             ok and "shell 9.5.1" in seg and "servicos 9.4.0" in seg)
        print("SEG-SOMB:", seg[-400:], flush=True)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("bootG: shell relancado", g.esperar_delta("propria> ", 300, antes))
        ok, seg = shell_cmd(g, "ajuda", "desligar  - desliga a maquina", 120)
        nota("ajuda (9.5.1): lista desligar", ok)
        nota("ajuda (9.5.1): lista reiniciar", "reiniciar - reinicia a maquina" in seg)
        ok, seg = shell_cmd(g, "atualizar historico", "nenhum manifesto guardado ainda", 180)
        nota("historico: baseline vazio (corrente ainda nao ancorada)", ok)
        ok, seg = shell_cmd(g, "atualizar", "Sistema atualizado: nenhum componente novo", 600)
        nota("ancora: atualizar @v7 sem baixar nada", ok)
        nota("ancora: v7 ancora o historico local",
             "este manifesto ancora o historico local" in seg)
        print("SEG-ANCORA:", seg[-400:], flush=True)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 180)
        nota("historico: ancora v7 integra", ok and "manifesto 7" in seg)
        print("SEG-HIST7:", seg[-350:], flush=True)
        shutil.copyfile(os.path.join(BASE, "repo", "manifesto.json"), os.path.join(repo, "manifesto.json"))
        shutil.copyfile(os.path.join(BASE, "repo", "manifesto.json.sig"), os.path.join(repo, "manifesto.json.sig"))
        shutil.copyfile(os.path.join(BASE, "repo", "shell-9.5.1.tar.gz"), os.path.join(repo, "shell-9.5.1.tar.gz"))
        _antigo = os.path.join(repo, "shell-9.5.0.tar.gz")
        if os.path.exists(_antigo): os.remove(_antigo)
        print("=== repo trocado para v8 ===", flush=True)
        ok, seg = shell_cmd(g, "atualizar", "Sistema atualizado: nenhum componente novo", 600)
        nota("atualizar v8: nada novo (9.5.1 ja aplicado)", ok)
        nota("atualizar v8: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v8: corrente conferida (anterior=v7)",
             "Corrente de manifestos: encadeamento conferido." in seg)
        print("SEG-ATU8:", seg[-450:], flush=True)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 180)
        nota("historico: 7+8 integro", ok and "manifesto 7" in seg and "manifesto 8" in seg)
        print("SEG-HIST8:", seg[-350:], flush=True)
        ok, seg = shell_cmd(g, "agora", "20", 120)
        nota("regressao: agora responde", ok)
        antes = len(g.texto())
        g.enviar("reiniciar")
        okmsg = g.esperar_delta("Reiniciando o Propria OS...", 120, antes)
        nota("reiniciar: mensagem do shell 9.5.1", okmsg)
        okboot = g.esperar_delta("propria> ", 1500, antes)
        nota("reiniciar: a VM reiniciou de verdade (prompt voltou)", okboot and okmsg)
        nota("reiniciar: processo QEMU segue vivo", g.qemu.poll() is None)
        ok, seg = shell_cmd(g, "versao", "Propria OS 9.1", 120)
        nota("pos-reiniciar: shell responde (versao)", ok)
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 120, antes)
        nota("desligar: mensagem do shell 9.5.1", okmsg)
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
