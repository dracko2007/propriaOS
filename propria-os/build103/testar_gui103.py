#!/usr/bin/env python3
# Aceite GUI build103 (lote desktop 9.3.0/motor 9.5/apps 9.3.2)
# sobre a imagem JA atualizada pelo testar_ota103.py.
# Boot A: menu de linha inteira (Terminal/Gestor pelos ROTULOS),
#   glifos de titulo do xterm, minimizar -> Janelas -> restaurar,
#   Fotos com midia envenenada plantada (zz-ruim.jpg), Saude,
#   Configuracoes Wi-Fi (hwsim), secao de energia (screenshot),
#   Suspender de verdade + system_wakeup, relogio, shell wifi.
#   Pausas: coords.txt (botao minimizar do xterm) e coords2.txt
#   (linha do xterm no popup Janelas) - eu leio os screenshots.
# Boot B: Sair (sessao grafica morre, console fica), Reiniciar
#   pelo menu (VM reinicia), Desligar pelo menu (VM desliga).
import os, re, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build103"
IMG = os.path.join(BASE, "teste-a-copia.img")
SER = os.path.join(BASE, "ser-103g.sock")
MON = os.path.join(BASE, "mon-103g.sock")
PORTA_HTTP = 8899

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "2048",
            "-hda", IMG,
            "-boot", "order=c", "-display", "none", "-vga", "none",
            "-device", "VGA,vgamem_mb=64,xres=1920,yres=1080",
            "-usb", "-device", "usb-tablet",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0",
            "-device", "e1000,netdev=n0",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None; self.msock = None
        for _ in range(300):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SER); s.settimeout(2); self.sock = s; break
            except OSError: time.sleep(0.5)
        for _ in range(300):
            try:
                m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                m.connect(MON); m.settimeout(2); self.msock = m; break
            except OSError: time.sleep(0.5)
        if self.sock is None or self.msock is None:
            raise RuntimeError("serial/monitor nao conectou")
        self.buf = []; self.lock = threading.Lock(); self.vivo = True
        self.mlock = threading.Lock()
        threading.Thread(target=self._leitor, daemon=True).start()
        threading.Thread(target=self._digitador, daemon=True).start()
    def _digitador(self):
        # ISOLINUX para no prompt 'boot:' sem ecoar no serial:
        # digitacao CEGA ('lts' aos ~35s; reforco aos ~130s so
        # se o serial ainda estiver vazio) + gatilho classico
        # se o prompt um dia aparecer no serial.
        ini = time.time()
        feitos = set()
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
                    self.monitor("sendkey " + k, 0.25)
                self.monitor("sendkey ret", 0.5)
                for marca in (35, 130, 360, 600, 900, 1200):
                    if t > marca: feitos.add(marca)
                time.sleep(5)
                continue
            time.sleep(3)
    def _leitor(self):
        log = open(os.path.join(BASE, "logs", "serial-gui.txt"), "ab")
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
    def monitor(self, cmd, espera=0.6):
        with self.mlock:
            self.msock.sendall((cmd + "\n").encode())
            time.sleep(espera)
            out = b""
            try:
                while True:
                    b = self.msock.recv(65536)
                    if not b: break
                    out += b
                    if len(b) < 65536: break
            except (socket.timeout, TimeoutError): pass
            return out.decode("utf-8", "replace")
    def screendump(self, ppm):
        self.monitor("screendump " + ppm, 1.2)
    def desligar(self):
        self.enviar("poweroff")
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()

def root_cmd(g, cmd, marcador, timeout=90):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def dump(g, nome):
    ppm = os.path.join(BASE, nome + ".ppm")
    g.screendump(ppm)
    subprocess.run(["python3", "/home/hatch/workspace/propria-os/build89/ppm2png.py",
                    ppm, os.path.join(BASE, nome + ".png")], capture_output=True)
    print("dump:", nome, flush=True)

def clicar(g, x, y, espera=2):
    g.enviar("DISPLAY=:0 python3 /tmp/clicar.py %d %d" % (x, y))
    time.sleep(espera)

def digitar(g, texto):
    for ch in texto:
        if ch.isupper():
            g.monitor("sendkey shift-" + ch.lower())
        elif ch == " ":
            g.monitor("sendkey spc")
        else:
            g.monitor("sendkey " + ch)
        time.sleep(0.15)
    time.sleep(0.5)

def esperar_coords(nome, timeout=2400):
    p = os.path.join(BASE, nome)
    ini = time.time()
    while time.time() - ini < timeout:
        if os.path.exists(p):
            with open(p) as f:
                partes = f.read().split()
            os.remove(p)
            return int(partes[0]), int(partes[1])
        time.sleep(5)
    raise RuntimeError("timeout esperando " + nome)

def abrir_shell(g, timeout=300):
    antes = len(g.texto())
    g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
    return g.esperar_delta("propria> ", timeout, antes)

def digitar_lts(g, espera_antes=40):
    time.sleep(espera_antes)
    for k in ("l", "t", "s"):
        g.monitor("sendkey " + k, 0.25)
    g.monitor("sendkey ret", 0.5)

def esperar_pos_reboot(g, desde, timeout_total=1500):
    # Apos um reboot dentro do guest, o isolinux para no
    # 'boot:' de novo: digita 'lts' e espera o shell; repete a
    # digitacao se o shell nao voltar em ~4 minutos.
    digitar_lts(g)
    ini = time.time()
    while time.time() - ini < timeout_total:
        if g.esperar_delta("propria> ", 240, desde):
            return True
        if g.qemu.poll() is not None:
            return False
        digitar_lts(g, 10)
    return False

def esperar_x(g, tentativas=60):
    for _ in range(tentativas):
        ok, seg = root_cmd(g, "test -S /tmp/.X11-unix/X0 && echo XSIM || echo XNAO", "XFIM", 30)
        if "XSIM" in seg: return True
        time.sleep(5)
    return False

def ps_tem(g, padrao):
    ok, seg = root_cmd(g, "ps | grep -c '[%s]%s'" % (padrao[0], padrao[1:]), "PSFIM", 60)
    if not ok: return False
    corpo = seg.split("PSFIM")[0].strip().split("\n")
    try:
        return int(corpo[-1].strip()) >= 1
    except (ValueError, IndexError):
        return False

# Geometria 1920x1080: barra y=1040; menu 470x376 em (0,664).
INICIAR = (50, 1060)
JANELAS_BTN = (146, 1060)
def menu_item(x_rel, y_rel):
    return (x_rel, 664 + y_rel + 16)

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"],
                         cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

# ================= BOOT A =================
print("=== BOOT A: GUI completa ===", flush=True)
g = Guest()
try:
    nota("A boot: shell abriu", g.esperar("propria> ", 1800))
    g.enviar("sair")
    nota("A boot: root de teste", g.esperar("MODO TESTE", 60))
    ok, seg = root_cmd(g, "wget -q -O /tmp/clicar.py http://10.0.2.2:8899/clicar.py; "
                          "wget -q -O /tmp/ap-teste.sh http://10.0.2.2:8899/ap-teste.sh; "
                          "wget -q -O /tmp/dhcp-teste.py http://10.0.2.2:8899/dhcp-teste.py; "
                          "ls /tmp/clicar.py; echo BUSCAOK", "BUSCAOK2", 120)
    nota("A: clicar.py + fixture AP no guest", ok)
    ok, seg = root_cmd(g, "cp /opt/propria/icones/fotos.png /opt/propria/dados/midia/foto-boa.png; "
                          "printf 'texto puro, nao e imagem' > /opt/propria/dados/midia/zz-ruim.jpg; "
                          "ls /opt/propria/dados/midia/; echo MIDIASOK", "MIDIASOK2", 60)
    nota("A: midia envenenada plantada (foto-boa.png + zz-ruim.jpg)", ok and "zz-ruim.jpg" in seg)
    nota("A: servidor X no ar", esperar_x(g))
    root_cmd(g, "chvt 7; echo CHVTFIM", "CHVTFIM2", 60)
    time.sleep(20)
    dump(g, "gui103-desktop")

    # menu de linha inteira: ROTULO do Terminal
    clicar(g, *INICIAR, 3)
    dump(g, "gui103-menu")
    clicar(g, *menu_item(100, 38), 6)
    nota("A menu: clique no ROTULO do Terminal abriu o xterm", ps_tem(g, "xterm"))
    dump(g, "gui103-xterm")
    # ROTULO do Gestor de arquivos
    clicar(g, *INICIAR, 3)
    clicar(g, *menu_item(300, 198), 6)
    nota("A menu: clique no ROTULO do Gestor abriu o pcmanfm", ps_tem(g, "pcmanfm"))
    dump(g, "gui103-pcmanfm")

    # minimizar o xterm pelo botao de titulo (coords minhas)
    print("PAUSA1: coords.txt = MINX MINY (minimizar do xterm)", flush=True)
    minx, miny = esperar_coords("coords.txt")
    clicar(g, minx, miny, 4)
    dump(g, "gui103-minimizado")
    # Janelas: popup e restaura
    clicar(g, *JANELAS_BTN, 3)
    dump(g, "gui103-janelas")
    print("PAUSA2: coords2.txt = RX RY (linha do xterm no popup)", flush=True)
    rx, ry = esperar_coords("coords2.txt")
    clicar(g, rx, ry, 4)
    dump(g, "gui103-restaurado")
    nota("A janelas: xterm restaurado (processo vivo)", ps_tem(g, "xterm"))

    # Fotos com a midia envenenada
    clicar(g, *INICIAR, 3)
    clicar(g, *menu_item(300, 78), 8)   # ROTULO "Fotos e Vídeos"
    nota("A fotos: app abriu MESMO com arquivo ruim na midia", ps_tem(g, "fotos.propria"))
    dump(g, "gui103-fotos")
    clicar(g, 1220, 810, 3)             # botao Fechar do Fotos (janela 760x620 em (580,230))
    nota("A fotos: fechou pelo botao", not ps_tem(g, "fotos.propria"))

    # Saude
    clicar(g, *INICIAR, 3)
    clicar(g, *menu_item(300, 278), 10) # ROTULO "Saúde"
    nota("A saude: app abriu", ps_tem(g, "saude.propria"))
    dump(g, "gui103-saude")

    # Wi-Fi: AP falso + Configuracoes
    ok, seg = root_cmd(g, "sh /tmp/ap-teste.sh", "AP-SETUP-FIM", 300)
    nota("A wifi: AP falso no ar (hwsim)", ok)
    clicar(g, *INICIAR, 3)
    clicar(g, *menu_item(60, 238), 8)   # ROTULO "Configurações"
    dump(g, "gui103-config")
    clicar(g, 740, 542, 14)             # Escanear (janela 620x750 em (650,165))
    dump(g, "gui103-config-scan")
    clicar(g, 950, 579, 2)              # linha RedeTeste (slot 0)
    clicar(g, 820, 781, 2)              # campo senha
    digitar(g, "senhaWifi123")
    clicar(g, 716, 820, 5)              # Conectar
    time.sleep(25)
    dump(g, "gui103-config-conectado")
    ok, seg = root_cmd(g, "cat /opt/propria/rede-estado.tmp; echo ---; "
                          "ls -l /opt/propria/dados/.config/rede.conf; "
                          "cat /opt/propria/dados/.config/rede.conf; echo REDEFIM", "REDEFIM2", 60)
    nota("A wifi: estado wifi/RedeTeste com IP", ok and "wifi|RedeTeste|192.168.77." in seg)
    nota("A wifi: rede.conf salvo com o SSID", ok and "wifi_ssid=RedeTeste" in seg)
    print("SEG-REDE:", seg[-400:], flush=True)

    # Secao de energia: screenshot do menu + Suspender de verdade
    clicar(g, *INICIAR, 3)
    dump(g, "gui103-menu-energia")
    clicar(g, 281, 1023, 6)             # botao Suspender
    st = g.monitor("info status", 1.0)
    nota("A energia: Suspender suspendeu a VM", "suspend" in st)
    print("info status pos-suspender:", st.strip().split("\n")[0] if st else "?", flush=True)
    g.monitor("system_wakeup", 1.0)
    time.sleep(6)
    st = g.monitor("info status", 1.0)
    nota("A energia: VM acordou (running)", "running" in st)
    dump(g, "gui103-pos-suspender")
    ok, seg = root_cmd(g, "echo ACORDADO", "ACORDADO2", 60)
    nota("A energia: guest responde apos acordar", ok)

    # Regressao: relogio anda + shell wifi coerente
    dump(g, "gui103-clock1")
    time.sleep(65)
    dump(g, "gui103-clock2")
    nota("A shell reabriu", abrir_shell(g))
    antes = len(g.texto())
    g.enviar("wifi")
    nota("A regressao: shell 'wifi' mostra a mesma rede",
         g.esperar_delta("Wi-Fi RedeTeste", 120, antes))
    with open(os.path.join(BASE, "logs", "gui103-bootA.txt"), "w") as f:
        f.write(g.texto())
    g.enviar("sair"); g.esperar("MODO TESTE", 60)
finally:
    g.desligar()
nota("A fim: VM desligou", g.qemu.poll() is not None)

# ================= BOOT B: energia de verdade =================
print("=== BOOT B: Sair / Reiniciar / Desligar pelo menu ===", flush=True)
g = Guest()
try:
    nota("B boot: shell abriu", g.esperar("propria> ", 1800))
    g.enviar("sair")
    nota("B boot: root de teste", g.esperar("MODO TESTE", 60))
    ok, seg = root_cmd(g, "wget -q -O /tmp/clicar.py http://10.0.2.2:8899/clicar.py; echo BUSCAOK", "BUSCAOK2", 120)
    nota("B: clicar.py no guest", ok)
    nota("B: servidor X no ar", esperar_x(g))
    root_cmd(g, "chvt 7; echo CHVTFIM", "CHVTFIM2", 60)
    time.sleep(20)
    dump(g, "bootb-desktop")
    # Sair: a sessao grafica morre; o console serial (root) fica.
    clicar(g, *INICIAR, 3)
    clicar(g, 380, 1023, 8)             # botao Sair
    ok, seg = root_cmd(g, "ps | grep -c '[X]org'; echo XFIM", "XFIM2", 60)
    n_xorg = -1
    try: n_xorg = int(seg.split("XFIM")[0].strip().split("\n")[-1].strip())
    except (ValueError, IndexError): pass
    nota("B sair: servidor X encerrou (logout de verdade)", ok and n_xorg == 0)
    dump(g, "bootb-pos-sair")
    # Volta via reboot do root e prova o Reiniciar pelo menu.
    antes = len(g.texto())
    g.enviar("reboot")
    nota("B: VM reiniciou (volta do Sair)", esperar_pos_reboot(g, antes))
    g.enviar("sair")
    nota("B: root pos-reboot", g.esperar("MODO TESTE", 60))
    root_cmd(g, "wget -q -O /tmp/clicar.py http://10.0.2.2:8899/clicar.py; echo BUSCAOK", "BUSCAOK2", 120)
    nota("B: X no ar de novo", esperar_x(g))
    root_cmd(g, "chvt 7; echo CHVTFIM", "CHVTFIM2", 60)
    time.sleep(20)
    dump(g, "bootb-desktop2")
    clicar(g, *INICIAR, 3)
    clicar(g, 165, 1023, 3)             # botao Reiniciar
    dump(g, "bootb-conf-reiniciar")
    antes = len(g.texto())
    clicar(g, 840, 576, 5)              # Confirmar (janela 380x150 em (770,465))
    nota("B reiniciar: VM reiniciou a partir do menu",
         esperar_pos_reboot(g, antes))
    g.enviar("sair")
    g.esperar("MODO TESTE", 60)
    root_cmd(g, "wget -q -O /tmp/clicar.py http://10.0.2.2:8899/clicar.py; echo BUSCAOK", "BUSCAOK2", 120)
    esperar_x(g)
    time.sleep(20)
    dump(g, "bootb-pos-reiniciar")
    # Desligar pelo menu: o processo QEMU tem de encerrar.
    clicar(g, *INICIAR, 3)
    clicar(g, 58, 1023, 3)              # botao Desligar
    dump(g, "bootb-conf-desligar")
    clicar(g, 840, 576, 5)              # Confirmar
    ini = time.time()
    while g.qemu.poll() is None and time.time() - ini < 240: time.sleep(2)
    nota("B desligar: VM desligou a partir do menu", g.qemu.poll() is not None)
    with open(os.path.join(BASE, "logs", "gui103-bootB.txt"), "w") as f:
        f.write(g.texto())
finally:
    g.vivo = False
    if g.qemu.poll() is None: g.qemu.kill()
    httpd.terminate()
ok = sum(1 for _, r in resultados if r)
print("RESULTADO-GUI103: %d/%d" % (ok, len(resultados)), flush=True)
