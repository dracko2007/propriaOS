#!/usr/bin/env python3
# Revisao Wi-Fi do Terminal - REGRESSAO CABO: o par Terminal+Server
# no segmento socket, como no aceite da Etapa 9 (fase 2), com a
# imagem NOVA (teste-cabo.img, fixture com ip estatico). Prova:
# xrdp pronto (sonda X.224), ping, estado "cabo" no arquivo e na
# tela, login alice -> sessao, queda -> login limpo, grep sem
# senha de sessao nos dados, login bruno -> sessao.
import os, re, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99wifi"
IMG = os.path.join(BASE, "teste-cabo.img")
SER = os.path.join(BASE, "ser-reg.sock")
MON = os.path.join(BASE, "mon-reg.sock")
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
            "-hda", IMG, "-boot", "order=c", "-display", "none",
            "-accel", "tcg,tb-size=128",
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

print("=== REGRESSAO: espera xrdp (sonda X.224) ===", flush=True)
ini = time.time(); pronto = False
while time.time() - ini < 1800 and not pronto:
    pronto = xrdp_pronto()
    if not pronto: time.sleep(20)
nota("xrdp do Server respondeu (CC)", pronto)

g = Guest()
try:
    nota("boot: console MODO TESTE", g.esperar("MODO TESTE", 900))
    ok, seg = cmd(g, "ping -c 3 -W 3 10.99.0.2 | tail -2; echo ---; cat /opt/propria/rede-estado.tmp", "FIMPING", 180)
    print("SEG-PING:", seg[-800:], flush=True)
    nota("ping no Server pelo segmento", "0% packet loss" in seg and "100% packet loss" not in seg)
    nota("estado da rede = cabo com ip estatico", "cabo" in seg and "10.99.0.3" in seg)
    time.sleep(25)
    nota("screenshot login (cabo)", shot(g, "reg-login-cabo"))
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
        shot(g, "reg-form-" + rotulo)
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 45, CY + 363), "FX5")
        print("login %s disparado" % rotulo, flush=True)

    print("=== REGRESSAO: LOGIN ALICE ===", flush=True)
    login("alice", SENHA_A, "alice")
    time.sleep(120)
    shot(g, "reg-alice-1")
    ok, seg = cmd(g, "ps -eo args | grep '[x]freerdp' | head -1; tail -4 /tmp/rdp.log", "FRDP1", 60)
    print("SEG-FRDP1:", seg[-700:], flush=True)
    nota("xfreerdp em sessao (alice)", "xfreerdp" in seg and "/v:10.99.0.2" in seg)
    time.sleep(60)
    nota("screenshot: sessao da alice", shot(g, "reg-alice-2"))

    print("=== REGRESSAO: DESCONECTA ===", flush=True)
    cmd(g, "pkill xfreerdp; sleep 2; echo OKK", "FIMK", 60)
    time.sleep(15)
    nota("screenshot: retorno ao login", shot(g, "reg-pos-queda"))
    ok, seg = cmd(g, "grep -r 'senhaA123' /opt/propria/dados/ /opt/propria/*.tmp 2>/dev/null; echo GREP=$?; "
                     "echo ---; cat /opt/propria/dados/.config/terminal.conf", "FIMPOS", 60)
    print("SEG-POS:", seg[-700:], flush=True)
    nota("nenhuma senha de sessao gravada (grep)", "GREP=1" in seg)
    nota("terminal.conf mantem servidor/ip", "servidor=10.99.0.2" in seg and "ip=10.99.0.3/24" in seg)

    print("=== REGRESSAO: LOGIN BRUNO ===", flush=True)
    login("bruno", SENHA_B, "bruno")
    time.sleep(120)
    shot(g, "reg-bruno-1")
    time.sleep(60)
    nota("screenshot: sessao do bruno", shot(g, "reg-bruno-2"))
    ok, seg = cmd(g, "ps -eo args | grep -c '[x]freerdp'; pkill xfreerdp; echo FIMB", "FIMB2", 60)
    nota("xfreerdp em sessao (bruno)", ok and not re.search(r"\n0\n", seg))
finally:
    try: g.desligar()
    except Exception: pass

ok = sum(1 for _n, o in resultados if o)
print("=== RESULTADO REGRESSAO: %d/%d ===" % (ok, len(resultados)), flush=True)
with open(os.path.join(BASE, "logs", "aceite-regressao.log"), "w") as f:
    for n, o in resultados:
        f.write(("OK: " if o else "FALHOU: ") + n + "\n")
    f.write("=== RESULTADO REGRESSAO: %d/%d ===\n" % (ok, len(resultados)))
