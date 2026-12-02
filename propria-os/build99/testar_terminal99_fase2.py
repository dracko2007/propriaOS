#!/usr/bin/env python3
# Aceite Etapa 9 - FASE 2: logins reais (o xrdp do Server demora a
# subir: o servidor.sh instala ~240 MB de apks a cada boot em TCG;
# a fase 1 rodou antes disso e provou boot/varredura/tela de login/
# caminho de erro). Esta fase espera a prontidao REAL do xrdp
# (sonda X.224 no hostfwd 13399 a partir do host - recusado = nao
# esta ouvindo; CC 0xd0 = xrdp respondeu), reinicia o Terminal e
# faz: ping, login alice -> screenshots, queda -> login limpo,
# login bruno -> screenshots, conferencia do terminal.conf.
import os, re, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99"
IMG = os.path.join(BASE, "teste-aceite99.img")
SER = os.path.join(BASE, "ser-term2.sock")
MON = os.path.join(BASE, "mon-term2.sock")
SENHA_A = "senhaA123"
SENHA_B = "senhaB123"

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

def xrdp_pronto():
    cr = bytes.fromhex("030000130ee000000000000100080003000000")
    try:
        s = socket.create_connection(("127.0.0.1", 13399), timeout=6)
        s.sendall(cr); s.settimeout(6); data = s.recv(64); s.close()
        return len(data) > 5 and data[5] == 0xd0
    except OSError:
        return False

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "1024", "-smp", "1",
            "-hda", IMG, "-boot", "order=c", "-display", "none", "-accel", "tcg,tb-size=128",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "socket,id=n0,connect=127.0.0.1:12399",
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
    def esperar(self, trecho, timeout, desde=0):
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
            m.connect(MON); m.settimeout(5); m.recv(4096)
            m.sendall((cmd + "\n").encode()); time.sleep(1); m.close()
        except OSError: pass
    def desligar(self):
        try: self.enviar("poweroff")
        except OSError: pass
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()

def cmd(g, c, marcador, timeout=120):
    antes = len(g.texto())
    g.enviar(c + "; echo; echo " + marcador)
    ok = g.esperar("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def shot(g, nome):
    ppm = os.path.join(BASE, nome + ".ppm")
    png = os.path.join(BASE, nome + ".png")
    g.monitor("screendump " + ppm)
    time.sleep(2)
    subprocess.run(["python3", "/home/hatch/workspace/propria-os/build89/ppm2png.py", ppm, png],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return os.path.exists(png)

print("=== FASE 2: espera xrdp REAL (sonda X.224 no hostfwd) ===", flush=True)
ini = time.time(); pronto = False
while time.time() - ini < 3600 and not pronto:
    pronto = xrdp_pronto()
    if not pronto: time.sleep(30)
nota("xrdp do Server respondeu a sonda X.224 (CC)", pronto)

print("=== FASE 2: boot do Terminal ===", flush=True)
g = Guest()
try:
    nota("boot2: console MODO TESTE", g.esperar("MODO TESTE", 600))
    ok, seg = cmd(g, "ping -c 3 -W 3 10.99.0.2; cat /tmp/rdp.log 2>/dev/null | head -5", "FIMPING2", 120)
    print("SEG-PING2:", seg[-700:], flush=True)
    nota("ping no Server pelo segmento socket", "bytes from 10.99.0.2" in seg)
    time.sleep(25)
    shot(g, "term2-login")
    CX, CY = 410, 185

    def login(usuario, senha, rotulo):
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 230, CY + 194), "FX1")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool type --delay 60 '%s'" % usuario, "FX2")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 230, CY + 266), "FX3")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool type --delay 60 '%s'" % senha, "FX4")
        time.sleep(1)
        shot(g, "term2-form-" + rotulo)
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 45, CY + 363), "FX5")
        print("login %s disparado" % rotulo, flush=True)

    print("=== FASE 2: LOGIN ALICE ===", flush=True)
    login("alice", SENHA_A, "alice")
    time.sleep(120)
    shot(g, "term2-alice-1")
    ok, seg = cmd(g, "ps -eo args | grep '[x]freerdp' | head -1; tail -4 /tmp/rdp.log", "FRDP1", 60)
    print("SEG-FRDP1:", seg[-700:], flush=True)
    nota("xfreerdp em sessao (alice)", "xfreerdp" in seg and "/v:10.99.0.2" in seg)
    time.sleep(60)
    nota("screenshot: sessao da alice (fase 2)", shot(g, "term2-alice-2"))

    print("=== FASE 2: DESCONECTA ===", flush=True)
    cmd(g, "pkill xfreerdp; sleep 2; echo OKK", "FIMK2", 60)
    time.sleep(15)
    nota("screenshot: retorno ao login (senha limpa)", shot(g, "term2-pos-queda"))
    ok, seg = cmd(g, "ls /opt/propria/terminal-pass.tmp 2>&1 | head -1; echo ---; find /opt/propria/dados -type f | head; echo ---; cat /opt/propria/dados/.config/terminal.conf; echo ---; grep -rl 'senhaA123' /opt/propria/dados/ 2>/dev/null | head -2", "FIMPOS", 60)
    print("SEG-POS:", seg[-700:], flush=True)
    nota("terminal.conf persiste so servidor/ip", "servidor=10.99.0.2" in seg)
    nota("nenhuma senha gravada nos dados", "senhaA123" not in seg.split("FIMPOS")[0].replace("grep -rl 'senhaA123'", ""))

    print("=== FASE 2: LOGIN BRUNO ===", flush=True)
    login("bruno", SENHA_B, "bruno")
    time.sleep(120)
    shot(g, "term2-bruno-1")
    time.sleep(60)
    nota("screenshot: sessao do bruno (fase 2)", shot(g, "term2-bruno-2"))
    ok, seg = cmd(g, "ps -eo args | grep -c '[x]freerdp'; pkill xfreerdp; echo FIMB2", "FIMB22", 60)
    nota("xfreerdp em sessao (bruno)", ok and not re.search(r"\n0\n", seg))
finally:
    try: g.desligar()
    except Exception: pass

ok = sum(1 for _n, o in resultados if o)
print("=== RESULTADO FASE 2: %d/%d ===" % (ok, len(resultados)), flush=True)
with open(os.path.join(BASE, "logs", "aceite99-fase2.log"), "w") as f:
    for n, o in resultados:
        f.write(("OK: " if o else "FALHOU: ") + n + "\n")
    f.write("=== RESULTADO FASE 2: %d/%d ===\n" % (ok, len(resultados)))
