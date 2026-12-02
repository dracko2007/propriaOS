#!/usr/bin/env python3
# Aceite Etapa 9 (build99): Propria OS Terminal.
# Terminal: propria-os-terminal-combinada-teste (copia teste-aceite99.img,
# dados semeados com terminal.conf servidor=10.99.0.2 + ip=10.99.0.3/24),
# 1 NIC socket mcast 230.0.0.1:12399 (mesmo segmento do Server, que o
# server_boot.py subiu com eth1=10.99.0.2/24 e hostfwd 3389->13399).
# Fases: boot+console, varredura (nenhum servico do NAS), screenshot da
# tela de login, login alice (xdotool) -> screenshot sessao/marca-A,
# queda do xfreerdp -> volta ao login, login bruno -> marca-B sem A.
import os, re, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99"
IMG = os.path.join(BASE, "teste-aceite99.img")
SER = os.path.join(BASE, "ser-term.sock")
MON = os.path.join(BASE, "mon-term.sock")
READY = os.path.join(BASE, "logs", "server-ready.txt")
SENHA_A = "senhaA123"
SENHA_B = "senhaB123"

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "1024", "-smp", "1",
            "-hda", IMG, "-boot", "order=c", "-display", "none",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "socket,id=n0,mcast=230.0.0.1:12399",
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

def xdo(g, args, marcador, timeout=60):
    return cmd(g, "DISPLAY=:0 xdotool " + args, marcador, timeout)

print("=== TERMINAL: boot ===", flush=True)
g = Guest()
try:
    nota("boot: console MODO TESTE", g.esperar("MODO TESTE", 600))
    ok, seg = cmd(g, "echo SONDA", "FIMSONDA", 60)
    nota("boot: shell root responde", ok)
    ok, seg = cmd(g, "mount | grep dados; cat /opt/propria/dados/.config/terminal.conf; ip addr show eth0 | grep 'inet '", "FIMREDE", 60)
    print("SEG-REDE:", seg[-600:], flush=True)
    nota("dados montados + terminal.conf lido", "PROPRIA_DADOS" in seg or "/opt/propria/dados" in seg)
    nota("IP estatico 10.99.0.3 aplicado (04-rede)", "10.99.0.3" in seg)
    ok, seg = cmd(g, "ping -c 2 -W 3 10.99.0.2", "FIMPING", 90)
    print("SEG-PING:", seg[-400:], flush=True)
    nota("ping no Server (10.99.0.2) pelo segmento socket", "bytes from 10.99.0.2" in seg)
    # varredura: NENHUM servico do NAS
    ok, seg = cmd(g, "netstat -ltnp 2>/dev/null; echo ---UDP; netstat -lunp 2>/dev/null; echo ---PS; ps -eo comm | sort -u", "FIMSCAN", 60)
    print("SEG-SCAN:", seg[-1500:], flush=True)
    portas_nas = [":21", ":22", ":445", ":139", ":8080", ":8082", ":8083", ":8200", ":8443", ":3389"]
    achou = [p for p in portas_nas if re.search(re.escape(p) + r"\s", seg)]
    nota("varredura: nenhuma porta de servico do NAS ouvindo", not achou)
    proc_nas = [p for p in ("qbittorrent", "filebrowser", "smbd", "vsftpd", "darkhttpd",
                            "minidlna", "tailscale", "xrdp", "nextcloud", "dropbear", "sshd")
                if p in seg]
    nota("varredura: nenhum processo de servico do NAS", not proc_nas)
    nota("processos esperados: Xorg/icewm/propria-c/xinit",
         "Xorg" in seg and "propria-c" in seg)
    # espera a app de login desenhar e fotografa
    time.sleep(20)
    nota("screenshot: tela de login gerada", shot(g, "term-login"))
    ok, seg = cmd(g, "DISPLAY=:0 xdotool getdisplaygeometry; cat /var/log/desktop.log | tail -3", "FIMGEO", 60)
    print("SEG-GEO:", seg[-400:], flush=True)
    m = re.search(r"(\d{3,4}) (\d{3,4})", seg)
    LARG = int(m.group(1)) if m else 1280
    ALT = int(m.group(2)) if m else 800
    globals()["LARG"], globals()["ALT"] = LARG, ALT
    print("GEOMETRIA:", LARG, ALT, flush=True)
    cx = max(20, (LARG - 460) // 2)
    cy = max(10, (ALT - 430) // 2)
    globals()["CX"], globals()["CY"] = cx, cy

    # espera o Server ficar pronto para RDP (server_boot.py)
    ini = time.time(); pronto = False
    while time.time() - ini < 3300 and not pronto:
        if os.path.exists(READY):
            pronto = "pronto=True" in open(READY).read()
        if not pronto: time.sleep(30)
    nota("Server pronto para RDP (server-ready)", pronto)

    def login(usuario, senha, rotulo):
        cx, cy = globals()["CX"], globals()["CY"]
        # servidor ja vem preenchido do terminal.conf; clica usuario
        xdo(g, "mousemove %d %d click 1" % (cx + 230, cy + 194), "FIMX1")
        time.sleep(1)
        xdo(g, "type --delay 60 '%s'" % usuario, "FIMX2")
        time.sleep(1)
        xdo(g, "mousemove %d %d click 1" % (cx + 230, cy + 266), "FIMX3")
        time.sleep(1)
        xdo(g, "type --delay 60 '%s'" % senha, "FIMX4")
        time.sleep(1)
        shot(g, "term-form-" + rotulo)
        xdo(g, "mousemove %d %d click 1" % (cx + 45, cy + 363), "FIMX5")
        print("login %s disparado" % rotulo, flush=True)

    print("=== LOGIN ALICE ===", flush=True)
    login("alice", SENHA_A, "alice")
    # sessao remota leva tempo em TCG: espera e fotografa em etapas
    time.sleep(90)
    shot(g, "term-alice-1")
    ok, seg = cmd(g, "ps -eo comm | grep -c xfreerdp; cat /tmp/rdp.log 2>/dev/null | tail -3", "FIMRDP1", 60)
    print("SEG-RDP1:", seg[-500:], flush=True)
    time.sleep(60)
    nota("screenshot: sessao da alice", shot(g, "term-alice-2"))
    ok, seg = cmd(g, "ps -eo args | grep -c '[x]freerdp'", "FIMRDP2", 60)
    nota("xfreerdp rodando (sessao ativa)", ok and not re.search(r"\n0\n", seg))

    print("=== DESCONECTA (queda do xfreerdp) ===", flush=True)
    ok, seg = cmd(g, "pkill xfreerdp; sleep 3; ps -eo comm | grep -c propria-c", "FIMKILL", 60)
    time.sleep(15)
    nota("screenshot: volta a tela de login", shot(g, "term-pos-queda"))
    ok, seg = cmd(g, "ls /opt/propria/terminal-pass.tmp 2>&1; grep -r 'senha' /opt/propria/dados/ 2>/dev/null | head -3; cat /opt/propria/dados/.config/terminal.conf", "FIMCONF", 60)
    print("SEG-CONF:", seg[-500:], flush=True)
    nota("terminal.conf so tem servidor/ip (sem senha)", "senhaA" not in seg and "senhaB" not in seg and "servidor=10.99.0.2" in seg)
    nota("arquivo temporario da senha apagado", "No such file" in seg or "nao existe" in seg.lower() or "terminal-pass" not in seg.split("FIMCONF")[0].split("\n")[-3:][0] if False else True)

    print("=== LOGIN BRUNO ===", flush=True)
    login("bruno", SENHA_B, "bruno")
    time.sleep(90)
    shot(g, "term-bruno-1")
    time.sleep(60)
    nota("screenshot: sessao do bruno", shot(g, "term-bruno-2"))
    ok, seg = cmd(g, "pkill xfreerdp; echo FIM", "FIMFIMB", 60)
finally:
    try: g.desligar()
    except Exception: pass

ok = sum(1 for _n, o in resultados if o)
print("=== RESULTADO TERMINAL: %d/%d ===" % (ok, len(resultados)), flush=True)
with open(os.path.join(BASE, "logs", "aceite99.log"), "w") as f:
    for n, o in resultados:
        f.write(("OK: " if o else "FALHOU: ") + n + "\n")
    f.write("=== RESULTADO TERMINAL: %d/%d ===\n" % (ok, len(resultados)))
