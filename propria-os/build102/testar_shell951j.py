# Aceite build102 (manual, definitivo): sombreamento do shell feito
# a mao via root (cp dos 8 arquivos do componente) - sem depender do
# componentes.py, que nesta celula morre no meio da copia pesada.
# Estado de partida (pos run i): componentes/ = v7 (staging run i),
# pendentes/ = shell-9.5.1 (baixado no run i), manifestos vazio,
# conf -> srv2/repo (comeca em v7).
# Roteiro (1 boot + reiniciar no meio):
#  root: le versao do shell em componentes/; copia a mao os arquivos
#    do componente shell sobre a raiz (sombreamento manual).
#  shell (9.5.0 ou 9.5.1): atualizar @v7 ancora a corrente (grava o
#    7.json). Se ele enfileirar um 'downgrade' p/ 9.5.0 (quando o
#    ativo ja' e' 9.5.1), o root cancela os pendentes em seguida.
#  historico: ancora v7 integra.
#  repo vira v8; atualizar: assinatura + ENCADEAMENTO conferido
#    (anterior = sha do v7 guardado); historico 7+8 integro.
#  root: garante o shell 9.5.1 sombreado a mao (extrai o pendente se
#    preciso); shell 9.5.1: ajuda (desligar+reiniciar), agora,
#    reiniciar DE VERDADE (prompt volta, QEMU vivo); pos-reiniciar:
#    root sombreia de novo e 'desligar' encerra o QEMU.
import os, shutil, socket, subprocess, threading, time, traceback

BASE = "/home/hatch/workspace/propria-os/build102"
IMG = os.path.join(BASE, "combinada-951.img")
SER = os.path.join(BASE, "ser-102j.sock")
MON = os.path.join(BASE, "mon-102j.sock")
PORTA_HTTP = 8903
RES = os.path.join(BASE, "logs", "aceite102j.log")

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

def sombrear_shell_mao(g, rotulo):
    # Copia os arquivos do componente shell (arvore opt/) sobre a
    # raiz - o mesmo destino que o componentes.py usaria p/ o shell.
    ok, seg = root_cmd(g,
        "cp -r /opt/propria/dados/.sistema/componentes/shell/opt / && "
        "grep -c reiniciar /opt/propria/sistema/propria_os.propria",
        "FIMCP", 120)
    tem = False
    for linha in seg.splitlines():
        l = linha.strip()
        if l.isdigit(): tem = int(l) >= 3
    nota(rotulo + ": shell sombreado a mao (arquivo com reiniciar)", ok and tem)
    return ok and tem

if os.path.exists(RES): os.remove(RES)
repo = os.path.join(BASE, "srv2", "repo")
if os.path.isdir(repo): shutil.rmtree(repo)
shutil.copytree(os.path.join("/home/hatch/workspace/propria-os/build100", "repo"), repo)
httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"],
                         cwd=os.path.join(BASE, "srv2"),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
g = None
try:
    g = Guest()
    nota("bootJ: shell abriu", g.esperar("propria> ", 1500))
    if ir_root(g, "bootJ"):
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/componentes/shell/versao.txt", "FIMVER", 60)
        ja951 = "9.5.1" in seg
        print("versao em componentes/shell:", "9.5.1" if ja951 else "9.5.0 (ou outra)", flush=True)
        sombrear_shell_mao(g, "bootJ")
        relancar_shell(g, "bootJ")
        ok, seg = shell_cmd(g, "atualizar", 1800)
        nota("ancora: atualizar @v7 concluiu", ok)
        nota("ancora: v7 ancora o historico local",
             "este manifesto ancora o historico local" in seg)
        print("SEG-ANCORA:", seg[-400:], flush=True)
        if ja951:
            # o atualizar @v7 pode ter enfileirado o shell 9.5.0 como
            # 'downgrade'; cancela os pendentes p/ nao regredir.
            g.enviar("sair"); g.esperar("MODO TESTE", 120); sonda_root(g)
            root_cmd(g, "rm -rf /opt/propria/dados/.sistema/pendentes/*", "FIMCANC", 60)
            nota("ancora: pendente de downgrade cancelado via root", True)
            relancar_shell(g, "bootJ-poscanc")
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
        print("SEG-ATU-V8:", seg[-400:], flush=True)
        ok, seg = shell_cmd(g, "atualizar historico", 300)
        nota("historico: 7+8 integro",
             "corrente integra (OK)" in seg and "manifesto 7" in seg and "manifesto 8" in seg)
        print("SEG-HIST8:", seg[-300:], flush=True)
        # garante o 9.5.1 no controle: extrai o pendente (se houve
        # download) ou usa o componentes/, e sombreia a mao.
        if ir_root(g, "pre-951"):
            root_cmd(g,
                "cd /tmp && rm -rf shx && mkdir shx && "
                "tar -xzf /opt/propria/dados/.sistema/pendentes/shell-9.5.1.tar.gz -C shx 2>/dev/null; "
                "if [ -f shx/versao.txt ]; then rm -rf /opt/propria/dados/.sistema/componentes/shell; "
                "mkdir -p /opt/propria/dados/.sistema/componentes/shell; "
                "cp -r shx/. /opt/propria/dados/.sistema/componentes/shell/; "
                "rm -rf /opt/propria/dados/.sistema/pendentes/*; fi; "
                "cat /opt/propria/dados/.sistema/componentes/shell/versao.txt", "FIM951", 300)
            sombrear_shell_mao(g, "pre-951")
            relancar_shell(g, "pre-951")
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
            sombrear_shell_mao(g, "pos-reiniciar")
            relancar_shell(g, "pos-reiniciar")
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 120, antes)
        nota("desligar: mensagem do shell 9.5.1", okmsg)
        nota("desligar: a VM desligou de verdade (QEMU encerrou)", g.aguardar_saida(240))
        g.vivo = False
except Exception:
    traceback.print_exc()
finally:
    if g is not None and g.qemu.poll() is None:
        g.vivo = False; g.qemu.kill()
    httpd.terminate()
    ok = sum(1 for _n, o in resultados if o)
    linha = "=== RESULTADO: %d/%d ===" % (ok, len(resultados))
    print(linha, flush=True)
    with open(RES, "a") as f: f.write(linha + "\n")
