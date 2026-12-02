#!/usr/bin/env python3
# Estagia a atualizacao COMPLETA (sem desligar no meio):
# boot -> recon do shell/registro -> atualizar com espera longa
# (o servicos de 258MB e o gargalo) -> poweroff limpo.
# O boot seguinte (testar_gui103) aplica os componentes.
import os, re, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build103"
IMG = os.path.join(BASE, "teste-a-copia.img")
SER = os.path.join(BASE, "ser-103.sock")
MON = os.path.join(BASE, "mon-103.sock")
PORTA_HTTP = 8899

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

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
            "-hda", IMG,
            "-boot", "order=c", "-display", "none", "-vga", "std",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0",
            "-device", "e1000,netdev=n0",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None
        for _ in range(300):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SER); s.settimeout(2); self.sock = s; break
            except OSError: time.sleep(0.5)
        if self.sock is None: raise RuntimeError("serial nao conectou")
        self.buf = []; self.lock = threading.Lock(); self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()
        threading.Thread(target=self._digitador, daemon=True).start()
    def _digitador(self):
        ini = time.time(); feitos = set()
        while self.vivo and self.qemu.poll() is None:
            t = time.time() - ini
            tail = self.texto()[-3000:]
            gatilho = re.search(r"boot:\s*$", tail) and "propria> " not in tail[-500:]
            cego = False
            for marca in (35, 130, 360, 600, 900, 1200):
                if t > marca and marca not in feitos and len(self.texto()) == 0:
                    cego = True
            if gatilho or cego:
                for k in ("l", "t", "s"):
                    mon_cmd("sendkey " + k, 0.25)
                mon_cmd("sendkey ret", 0.5)
                for marca in (35, 130, 360, 600, 900, 1200):
                    if t > marca: feitos.add(marca)
                time.sleep(5); continue
            time.sleep(3)
    def _leitor(self):
        log = open(os.path.join(BASE, "logs", "serial-aplicar.txt"), "ab")
        while self.vivo:
            try:
                b = self.sock.recv(4096)
                if not b: break
                log.write(b); log.flush()
                with self.lock: self.buf.append(b.decode("utf-8", "replace"))
            except (socket.timeout, TimeoutError): continue
            except OSError: break
        log.close()
    def texto(self):
        with self.lock: return "".join(self.buf)
    def esperar(self, trecho, timeout):
        return self.esperar_delta(trecho, timeout, 0)
    def esperar_delta(self, trecho, timeout, desde):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto()[desde:]: return True
            if self.qemu.poll() is not None: return False
            time.sleep(0.5)
        return False
    def enviar(self, s):
        try: self.sock.sendall((s + "\n").encode())
        except OSError: pass
    def desligar(self):
        self.enviar("poweroff")
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()

def root_cmd(g, cmd, marcador, timeout=120):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def abrir_shell(g, timeout=300):
    antes = len(g.texto())
    g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
    return g.esperar_delta("propria> ", timeout, antes)

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
g = Guest()
try:
    nota("boot: shell abriu", g.esperar("propria> ", 1800))
    g.enviar("sair")
    nota("boot: root de teste", g.esperar("MODO TESTE", 60))
    ok, seg = root_cmd(g,
        "grep -m2 -i 'versao\\|9\\.[0-9]' /opt/propria/sistema/propria_os.propria | head -5; "
        "echo ---; ls /opt/propria/sistema/ota/ 2>/dev/null; "
        "grep -rn 'componentes' /opt/propria/sistema/ota/*.py 2>/dev/null | head -5; "
        "echo RECONFIM", "RECONFIM2", 120)
    with open(os.path.join(BASE, "logs", "recon-shell.txt"), "w") as f:
        f.write(seg)
    print("RECON gravado", flush=True)
    nota("shell reabriu", abrir_shell(g))
    antes = len(g.texto())
    g.enviar("atualizar")
    ok = g.esperar_delta("sera aplicada no proximo boot", 5400, antes)
    seg = g.texto()[antes:].replace("\r\n", "\n")
    nota("atualizar: completou (frase final apareceu)", ok)
    nota("atualizar: assinatura verificada", "Assinatura do manifesto verificada" in seg)
    print("SEG-FIM:", seg[-500:], flush=True)
    with open(os.path.join(BASE, "logs", "aplicar-atualizar.txt"), "w") as f:
        f.write(seg)
    g.enviar("sair"); g.esperar("MODO TESTE", 60)
finally:
    g.desligar()
    httpd.terminate()
nota("fim: VM desligou", g.qemu.poll() is not None)
ok = sum(1 for _, r in resultados if r)
print("RESULTADO-APLICAR103: %d/%d" % (ok, len(resultados)), flush=True)
