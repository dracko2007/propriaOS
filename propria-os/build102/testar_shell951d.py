# Aceite build102 (boot4): provas finais com o shell 9.5.1 no controle.
# O disco ja tem o v8 aplicado (shell 9.5.1 ativo). Um unico boot:
# ajuda lista desligar+reiniciar; historico mostra a ancora v7 integra;
# 'atualizar' contra o repo v8 confere o encadeamento (anterior=sha v7),
# grava o 8.json e diz que nao ha componente novo; historico passa a
# listar 7+8 integro; 'reiniciar' reinicia a VM de verdade (prompt
# volta, QEMU vivo); 'desligar' encerra o QEMU.
# Se o primeiro exec do console vier defasado (corrida com o
# sombreamento), um 'sair' forca o re-exec e a ajuda e' reconferida.
import os, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build102"
ISO = "/home/hatch/workspace/propria-os/propria-os-9.1.iso"
DADOS = os.path.join(BASE, "dados-951.img")
SER = os.path.join(BASE, "ser-102d.sock")
MON = os.path.join(BASE, "mon-102d.sock")
PORTA_HTTP = 8903
RES = os.path.join(BASE, "logs", "aceite102d.log")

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
    g = Guest()
    try:
        nota("boot4: shell abriu", g.esperar("propria> ", 1500))
        ok, seg = shell_cmd(g, "ajuda", "desligar  - desliga a maquina", 120)
        nota("ajuda: lista desligar", ok)
        if "reiniciar - reinicia a maquina" not in seg:
            print("ajuda sem reiniciar no 1o exec; forcando re-exec com 'sair'", flush=True)
            antes = len(g.texto())
            g.enviar("sair")
            g.esperar_delta("propria> ", 300, antes)
            ok, seg = shell_cmd(g, "ajuda", "desligar  - desliga a maquina", 120)
        nota("ajuda: lista reiniciar (shell 9.5.1 no controle)",
             "reiniciar - reinicia a maquina" in seg)
        print("SEG-AJUDA:", seg[-500:], flush=True)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 180)
        nota("historico: ancora v7 integra", ok and "manifesto 7" in seg)
        print("SEG-HIST7:", seg[-400:], flush=True)
        ok, seg = shell_cmd(g, "atualizar", "Sistema atualizado: nenhum componente novo", 600)
        nota("atualizar v8: nada novo (ja aplicado)", ok)
        nota("atualizar v8: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v8: corrente conferida (anterior=v7)",
             "Corrente de manifestos: encadeamento conferido." in seg)
        print("SEG-ATU8:", seg[-500:], flush=True)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 180)
        nota("historico: 7+8 integro apos a gravacao",
             ok and "manifesto 7" in seg and "manifesto 8" in seg)
        print("SEG-HIST8:", seg[-400:], flush=True)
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
