#!/usr/bin/env python3
# Rodada Terminal 9.1.3 - TESTE W: imagem de teste SEM rede
# cabeada (-nic none): tela de login renderizada (subtitulo com
# a edicao 9.1.3), motor 9.6 no guest, censo de portas (zero
# servicos), etapa Configurar Wi-Fi pela GUI (xdotool), conf
# nasce-0600, associacao WPA2 REAL via mac80211_hwsim com o
# wifi.sh NOVO (ssid hex + PSK PBKDF2, DHCP em duas fases com
# o dhcp-teste em C estatico na wlan1), senha invalida recusada
# sem tocar a conf gerada, app vivo em todos os fluxos e
# persistencia pos-reboot.
import hashlib
import os, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build110-terminal"
IMG = os.path.join(BASE, "scratch", "teste-wifi.img")
SER = os.path.join(BASE, "ser-wifi.sock")
MON = os.path.join(BASE, "mon-wifi.sock")
SSID = "RedeTeste"
SENHA_WIFI = "senhaWifi123"
PSK_ESPERADO = hashlib.pbkdf2_hmac(
    "sha1", SENHA_WIFI.encode(), SSID.encode(), 4096, 32).hex()
SSID_HEX = SSID.encode().hex()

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
            "-accel", "tcg,tb-size=128",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-nic", "none", "-no-reboot",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None
        import socket as sk
        for _ in range(100):
            try:
                s = sk.socket(sk.AF_UNIX, sk.SOCK_STREAM)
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
            except (TimeoutError, OSError):
                try:
                    import socket as sk; self.sock.settimeout(2)
                except Exception: pass
                continue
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
        import socket as sk
        try:
            m = sk.socket(sk.AF_UNIX, sk.SOCK_STREAM)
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

CX, CY = 410, 185  # formulario 1280x800
CY3 = 220          # etapa Configurar Wi-Fi

def gui_config_wifi(g):
    cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 330, CY + 363), "FGABRE")
    time.sleep(4)

def gui_preencher(g, ssid, senha, limpar_senha=False):
    cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 230, CY3 + 122), "FGF1")
    time.sleep(1)
    if ssid is not None:
        cmd(g, "DISPLAY=:0 xdotool key --repeat 40 BackSpace", "FGF1B")
        cmd(g, "DISPLAY=:0 xdotool type --delay 60 '%s'" % ssid, "FGF2")
        time.sleep(1)
    cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 230, CY3 + 194), "FGF3")
    time.sleep(1)
    if limpar_senha:
        cmd(g, "DISPLAY=:0 xdotool key --repeat 80 BackSpace", "FGF3B")
    cmd(g, "DISPLAY=:0 xdotool type --delay 60 '%s'" % senha, "FGF4")
    time.sleep(1)

def gui_conectar(g):
    cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 45, CY3 + 279), "FGCON")

def main():
    g = Guest()
    try:
        nota("boot: console MODO TESTE", g.esperar("MODO TESTE", 900))
        # ---- identidade do motor no guest ----
        ok, seg = cmd(g, "/opt/propria/propria-c --versao", "FIMVER", 60)
        nota("motor no guest = 9.6", "Propria 9.6 (motor nativo em C)" in seg)
        # ---- censo de portas: Terminal nasceu com zero servicos ----
        ok, seg = cmd(g, "ss -tln 2>/dev/null || netstat -tln 2>/dev/null; echo ---UDP; "
                         "ss -uln 2>/dev/null | head -5", "FIMPORTAS", 60)
        ouvindo = [l for l in seg.splitlines() if "LISTEN" in l]
        print("PORTAS:", seg[-600:], flush=True)
        nota("zero portas TCP ouvindo", len(ouvindo) == 0)
        # ---- tela de login renderizada ----
        time.sleep(30)
        nota("screenshot login (sem rede)", shot(g, "t913-wifi-login-semrede"))
        # ---- GUI: Configurar Wi-Fi, sem interface -> erro honesto ----
        gui_config_wifi(g)
        nota("screenshot tela Wi-Fi", shot(g, "t913-wifi-tela-config"))
        gui_preencher(g, SSID, SENHA_WIFI)
        nota("screenshot Wi-Fi preenchida", shot(g, "t913-wifi-preenchida"))
        gui_conectar(g)
        time.sleep(25)  # wifi.sh espera a interface ate ~10 s e volta
        nota("screenshot login pos-erro Wi-Fi", shot(g, "t913-wifi-login-erro"))
        ok, seg = cmd(g, "cat /opt/propria/dados/.config/terminal.conf; echo ---; "
                         "stat -c 'MODOCONF:%a' /opt/propria/dados/.config/terminal.conf; "
                         "cat /opt/propria/rede-estado.tmp", "FIMCONF", 60)
        print("CONF:", seg[-800:], flush=True)
        nota("terminal.conf ganhou wifi_ssid", "wifi_ssid=" + SSID in seg)
        nota("terminal.conf ganhou wifi_senha", "wifi_senha=" + SENHA_WIFI in seg)
        nota("servidor preservado no conf", "servidor=10.99.0.2" in seg)
        nota("terminal.conf modo 600 (nasce-0600)", "MODOCONF:600" in seg)
        nota("estado = erro sem interface", "sem-interface" in seg or "nao encontrada" in seg)
        # ---- hwsim: radios virtuais ----
        ok, seg = cmd(g, "modprobe mac80211_hwsim radios=2 2>&1; sleep 3; "
                         "ip link set wlan0 address 02:00:00:00:00:01 2>/dev/null; "
                         "ip link set wlan1 address 02:00:00:00:00:02 2>/dev/null; "
                         "ls /sys/class/net", "FIMHSIM", 120)
        print("HWSIM:", seg[-500:], flush=True)
        nota("hwsim criou wlan0/wlan1", "wlan0" in seg and "wlan1" in seg)
        # ---- AP WPA2 na wlan1 (binario renomeado p/ nao morrer no
        #      killall do wifi.sh) + servidor DHCP de teste em C ----
        cmd(g, "cp /usr/sbin/wpa_supplicant /tmp/wpa_ap; mkdir -p /var/run/wpa_ap", "FAP1", 60)
        cmd(g, "printf '%s\\n' 'country=US' 'ctrl_interface=/var/run/wpa_ap' 'network={' "
               "'ssid=\"RedeTeste\"' 'mode=2' 'frequency=2437' 'psk=\"senhaWifi123\"' "
               "'key_mgmt=WPA-PSK' 'proto=RSN' 'pairwise=CCMP' '}' > /tmp/ap.conf", "FAP2", 60)
        cmd(g, "ip link set wlan1 up; /tmp/wpa_ap -B -i wlan1 -c /tmp/ap.conf -P /tmp/ap.pid >>/tmp/ap.log 2>&1; "
               "sleep 3; ip addr add 192.168.77.1/24 dev wlan1; "
               "nohup /usr/sbin/dhcp-teste > /tmp/dhcp.log 2>&1 & sleep 2; "
               "cat /tmp/dhcp.log; tail -2 /tmp/ap.log; "
               "i=0; while [ $i -lt 45 ]; do st=$(wpa_cli -p /var/run/wpa_ap status 2>/dev/null | grep '^wpa_state'); "
               "echo AP-ESTADO: $st; [ \"$st\" != 'wpa_state=SCANNING' ] && [ -n \"$st\" ] && break; "
               "sleep 2; i=$((i+1)); done", "FAP3", 240)
        # ---- wifi.sh conectar (codigo de producao, conf nova) ----
        t0 = time.time()
        ok, seg = cmd(g, "/opt/propria/sistema/wifi.sh conectar; echo ---; "
                         "wpa_cli -i wlan0 status 2>/dev/null | grep -E 'wpa_state|^ssid|ip_address'; "
                         "ip -4 addr show wlan0 | grep inet; "
                         "echo CONFGERADA:; cat /tmp/wpa_supplicant.conf; "
                         "stat -c 'MODOWPA:%a' /tmp/wpa_supplicant.conf; "
                         "echo DHCPLOG:; cat /tmp/dhcp.log; "
                         "echo RESIDENTE:; ps -o pid,args | grep '[u]dhcpc'; "
                         "echo PIDF:; cat /var/run/udhcpc.wlan0.pid 2>/dev/null; "
                         "ping -I wlan0 -c 3 -W 3 192.168.77.1 | tail -2",
                      "FIMWIFI", 300)
        dur = time.time() - t0
        print("WIFI:", seg[-2200:], flush=True)
        nota("wifi.sh: WIFIOK com IP do DHCP de teste", "WIFIOK:192.168.77.10" in seg)
        nota("associacao WPA2 COMPLETED", "wpa_state=COMPLETED" in seg)
        nota("conectar retornou (chamador nao travou)", ok and dur < 300)
        nota("conf gerada: ssid em hex", ("ssid=" + SSID_HEX) in seg)
        nota("conf gerada: psk = PBKDF2 esperado", ("psk=" + PSK_ESPERADO) in seg)
        nota("conf gerada: sem a senha em claro", SENHA_WIFI not in
             seg.split("CONFGERADA:")[1].split("MODOWPA")[0] if "CONFGERADA:" in seg else False)
        nota("wpa_supplicant.conf modo 600", "MODOWPA:600" in seg)
        nota("DHCP de teste respondeu OFFER+ACK", "respondi tipo 2" in seg and "respondi tipo 5" in seg)
        nota("udhcpc residente (fase 2) vivo", "udhcpc -i wlan0 -b" in seg)
        nota("ping pela wlan0 ao AP", "0% packet loss" in seg and "100% packet loss" not in seg)
        # ---- login rele o estado: app relancada pelo xinitrc ----
        cmd(g, "pkill -f terminal_login.propria; sleep 1; echo RELANCA", "FIMREL", 60)
        time.sleep(30)
        nota("screenshot login (Wi-Fi conectado)", shot(g, "t913-wifi-login-conectado"))
        ok, seg = cmd(g, "cat /opt/propria/rede-estado.tmp; echo ---; "
                         "ps -o args | grep '[t]erminal_login' | head -2", "FIMEST", 60)
        nota("rede-estado.tmp = wifi com ip", "wifi|RedeTeste|ip:192.168.77" in seg.replace("\r", ""))
        nota("terminal_login vivo apos fluxos", "terminal_login.propria" in seg)
        # ---- GUI: senha invalida NAO pode tocar a conf gerada ----
        gui_config_wifi(g)
        gui_preencher(g, None, "curta", limpar_senha=True)
        gui_conectar(g)
        time.sleep(8)
        nota("screenshot login (senha invalida)", shot(g, "t913-wifi-login-senhainvalida"))
        ok, seg = cmd(g, "cat /opt/propria/rede-estado.tmp; echo ---; "
                         "grep '^psk=' /tmp/wpa_supplicant.conf; "
                         "stat -c 'MODOCONF:%a' /opt/propria/dados/.config/terminal.conf; "
                         "ps -o args | grep '[t]erminal_login' | head -1", "FIMINV", 60)
        print("INV:", seg[-700:], flush=True)
        nota("estado = senha fora do padrao", "fora do padrao" in seg)
        nota("conf gerada intacta (psk bom preservado)", ("psk=" + PSK_ESPERADO) in seg)
        nota("terminal.conf segue 600 apos salvar invalida", "MODOCONF:600" in seg)
        nota("terminal_login vivo apos senha invalida", "terminal_login.propria" in seg)
        # ---- GUI: restaura a senha boa e reconecta ----
        gui_config_wifi(g)
        gui_preencher(g, None, SENHA_WIFI, limpar_senha=True)
        gui_conectar(g)
        time.sleep(30)
        nota("screenshot login (reconectado)", shot(g, "t913-wifi-login-reconectado"))
        ok, seg = cmd(g, "cat /opt/propria/rede-estado.tmp; echo ---; "
                         "ps -o args | grep '[t]erminal_login' | head -1", "FIMREC", 60)
        nota("reconexao pela GUI: wifi com ip", "wifi|RedeTeste|ip:192.168.77" in seg.replace("\r", ""))
        nota("terminal_login vivo ao fim (espirito 9.6)", "terminal_login.propria" in seg)
    finally:
        g.desligar()
    # ---- REBOOT: persistencia ----
    g2 = Guest()
    try:
        nota("reboot: console MODO TESTE", g2.esperar("MODO TESTE", 900))
        ok, seg = cmd(g2, "cat /opt/propria/dados/.config/terminal.conf; echo ---; "
                          "cat /opt/propria/rede-estado.tmp 2>/dev/null", "FIMPERS", 60)
        print("PERS:", seg[-700:], flush=True)
        nota("wifi_ssid persiste apos reboot", "wifi_ssid=" + SSID in seg)
        nota("boot reaplicou o Wi-Fi (estado menciona a rede)",
             "wifi|" + SSID in seg.replace("\r", ""))
        time.sleep(20)
        nota("screenshot login pos-reboot", shot(g2, "t913-wifi-login-reboot"))
    finally:
        g2.desligar()
    ok_n = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO WIFI-T913: %d/%d ===" % (ok_n, len(resultados)), flush=True)
    with open(os.path.join(BASE, "logs", "aceite-wifi-t.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO WIFI-T913: %d/%d ===\n" % (ok_n, len(resultados)))

if __name__ == "__main__":
    main()
