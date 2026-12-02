# Aceite build102 (cirurgico): staging deterministico via root de
# teste + provas da corrente v7->v8 e dos comandos do shell 9.5.1.
# Motivacao (runs c-h): nesta celula TCG o pipeline automatico perde
# corridas (montagem loop, ENOSPC de tmpfs com 2G, download de 258MB
# truncado). O staging abaixo replica, via root e de forma sincrona,
# exatamente o que o aplicador/sombreador do sistema fazem:
# extrai os tars dos componentes para .sistema/componentes/<nome>/
# (o tar de servicos, truncado no disco, e' re-baixado e conferido
# por sha256) e roda o componentes.py oficial. Dai em diante, tudo
# e' o shell real: ancora v7, encadeamento v8, historico, reiniciar,
# desligar.
import os, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build102"
IMG = os.path.join(BASE, "combinada-951.img")
SER = os.path.join(BASE, "ser-102i.sock")
MON = os.path.join(BASE, "mon-102i.sock")
PORTA_HTTP = 8903
RES = os.path.join(BASE, "logs", "aceite102i.log")
SHA_SERV = "f5bd53901aa9e8b4"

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
    def poweroff_root(self):
        self.enviar("poweroff")
        if self.aguardar_saida(180): self.vivo = False; return
        mon_cmd("system_powerdown", 1)
        if self.aguardar_saida(120): self.vivo = False; return
        self.vivo = False; self.qemu.kill()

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

def ir_root(g, rotulo):
    g.enviar("sair")
    ok = g.esperar("MODO TESTE", 120)
    nota(rotulo + ": root de teste", ok)
    if ok: nota(rotulo + ": sonda root", sonda_root(g))
    return ok

def relancar_shell(g, rotulo, timeout=300):
    antes = len(g.texto())
    g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
    ok = g.esperar_delta("propria> ", timeout, antes)
    nota(rotulo + ": shell relancado", ok)
    return ok

def shell_cmd(g, cmd, timeout=120):
    antes = len(g.texto())
    if not g.enviar(cmd): return False, ""
    ok = g.esperar_delta("propria> ", timeout, antes)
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
    print("=== BOOT 1: staging via root + corrente v7->v8 ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell abriu", g.esperar("propria> ", 1500))
        if ir_root(g, "boot1"):
            ok, seg = root_cmd(g,
                "wget -q -O /tmp/servicos.tar.gz http://10.0.2.2:%d/repo/servicos-9.4.0.tar.gz; "
                "sha256sum /tmp/servicos.tar.gz" % PORTA_HTTP, "FIMWGET", 1500)
            nota("staging: servicos re-baixado, sha256 confere", ok and SHA_SERV in seg)
            ok, seg = root_cmd(g,
                "cd /opt/propria/dados/.sistema && "
                "for c in apps desktop motor servicos shell; do rm -rf componentes/$c; mkdir -p componentes/$c; done && "
                "tar -xzf pendentes/apps-9.3.1.tar.gz -C componentes/apps && "
                "tar -xzf pendentes/desktop-9.2.2.tar.gz -C componentes/desktop && "
                "tar -xzf pendentes/motor-9.4.tar.gz -C componentes/motor && "
                "tar -xzf /tmp/servicos.tar.gz -C componentes/servicos && "
                "tar -xzf pendentes/shell-9.5.0.tar.gz -C componentes/shell && "
                "rm -rf pendentes/* && "
                "for c in apps desktop motor servicos shell; do printf \"$c=\"; cat componentes/$c/versao.txt; done",
                "FIMAPLICA", 900)
            nota("staging: 5 componentes do v7 aplicados (versoes)",
                 ok and "apps=9.3.1" in seg and "desktop=9.2.2" in seg and "motor=9.4" in seg
                 and "servicos=9.4.0" in seg and "shell=9.5.0" in seg)
            print("SEG-APLICA:", seg[-350:], flush=True)
            ok, seg = root_cmd(g,
                "python3 /opt/propria/sistema/ota/componentes.py; "
                "grep sombreado /opt/propria/dados/.sistema/ota.log | tail -5", "FIMSOMB", 900)
            nota("staging: sombreamento oficial completo (5 comp.)",
                 ok and "shell 9.5.0" in seg and "servicos 9.4.0" in seg)
            print("SEG-SOMB:", seg[-350:], flush=True)
            relancar_shell(g, "boot1")
            ok, seg = shell_cmd(g, "ajuda", 120)
            nota("shell 9.5.0 no controle: ajuda lista desligar",
                 "desligar  - desliga a maquina" in seg)
            ok, seg = shell_cmd(g, "atualizar", 1800)
            nota("ancora: atualizar @v7 concluiu", ok)
            nota("ancora: v7 ancora o historico local",
                 "este manifesto ancora o historico local" in seg)
            nota("ancora: nada baixado (componentes ja' no v7)",
                 "Sistema atualizado: nenhum componente novo" in seg)
            print("SEG-ANCORA:", seg[-400:], flush=True)
            ok, seg = shell_cmd(g, "atualizar historico", 300)
            nota("historico: ancora v7 integra",
                 "corrente integra (OK)" in seg and "manifesto 7" in seg)
            print("SEG-HIST7:", seg[-300:], flush=True)
            shutil.copyfile(os.path.join(BASE, "repo", "manifesto.json"), os.path.join(repo, "manifesto.json"))
            shutil.copyfile(os.path.join(BASE, "repo", "manifesto.json.sig"), os.path.join(repo, "manifesto.json.sig"))
            shutil.copyfile(os.path.join(BASE, "repo", "shell-9.5.1.tar.gz"), os.path.join(repo, "shell-9.5.1.tar.gz"))
            _antigo = os.path.join(repo, "shell-9.5.0.tar.gz")
            if os.path.exists(_antigo): os.remove(_antigo)
            print("=== repo trocado para v8 ===", flush=True)
            ok, seg = shell_cmd(g, "atualizar", 1800)
            nota("atualizar v8: concluiu", ok)
            nota("atualizar v8: assinatura verificada", "Assinatura do manifesto verificada" in seg)
            nota("atualizar v8: corrente conferida (anterior=v7)",
                 "Corrente de manifestos: encadeamento conferido." in seg)
            nota("atualizar v8: SO o shell mudou (9.5.0 -> 9.5.1)",
                 "shell: 9.5.0 -> 9.5.1" in seg and "-> 9.4.0" not in seg
                 and "-> 9.3.1" not in seg and "-> 9.2.2" not in seg)
            print("SEG-ATU-V8:", seg[-400:], flush=True)
            ok, seg = shell_cmd(g, "atualizar historico", 300)
            nota("historico: 7+8 integro",
                 "corrente integra (OK)" in seg and "manifesto 7" in seg and "manifesto 8" in seg)
            print("SEG-HIST8:", seg[-300:], flush=True)
            ir_root(g, "boot1-fim")
    finally:
        g.poweroff_root()
    nota("boot1: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 2: shell 9.5.1 - ajuda, reiniciar, desligar ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu (9.5.1 aplicado pelo boot)", g.esperar("propria> ", 1500))
        if ir_root(g, "boot2"):
            ok, seg = root_cmd(g,
                "python3 /opt/propria/sistema/ota/componentes.py; "
                "grep sombreado /opt/propria/dados/.sistema/ota.log | tail -5", "FIMSOMB", 900)
            nota("boot2: sombreamento completo (incl. shell 9.5.1)",
                 ok and "shell 9.5.1" in seg)
            relancar_shell(g, "boot2")
        ok, seg = shell_cmd(g, "ajuda", 120)
        nota("ajuda (9.5.1): lista desligar", "desligar  - desliga a maquina" in seg)
        nota("ajuda (9.5.1): lista reiniciar", "reiniciar - reinicia a maquina" in seg)
        ok, seg = shell_cmd(g, "agora", 120)
        nota("regressao: agora responde", ok and "20" in seg)
        antes = len(g.texto())
        g.enviar("reiniciar")
        okmsg = g.esperar_delta("Reiniciando o Propria OS...", 120, antes)
        nota("reiniciar: mensagem do shell 9.5.1", okmsg)
        okboot = g.esperar_delta("propria> ", 1500, antes)
        nota("reiniciar: a VM reiniciou de verdade (prompt voltou)", okboot and okmsg)
        nota("reiniciar: processo QEMU segue vivo", g.qemu.poll() is None)
        ok, seg = shell_cmd(g, "versao", 300)
        nota("pos-reiniciar: shell responde (versao)", "Propria OS 9.1" in seg)
        if ir_root(g, "pos-reiniciar"):
            root_cmd(g, "python3 /opt/propria/sistema/ota/componentes.py", "FIMSOMB2", 900)
            relancar_shell(g, "pos-reiniciar")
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
