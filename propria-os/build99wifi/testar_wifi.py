#!/usr/bin/env python3
# Revisao Wi-Fi do Terminal - TESTE W: VM sozinha, SEM rede cabeada
# (-nic none, como o Surface Pro sem adaptador): tela de login com
# estado "sem conexao", etapa Configurar Wi-Fi pela GUI (xdotool),
# salvamento no terminal.conf, erro honesto sem interface, e depois
# a prova REAL de associacao WPA2 com radios virtuais
# mac80211_hwsim (AP wpa_supplicant mode=2 na wlan1 + udhcpd) e o
# wifi.sh conectar de producao na wlan0. Por fim, reboot e a
# persistencia do wifi_ssid no terminal.conf.
import os, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99wifi"
IMG = os.path.join(BASE, "teste-wifi.img")
SER = os.path.join(BASE, "ser-wifi.sock")
MON = os.path.join(BASE, "mon-wifi.sock")
SSID = "RedeTeste"
SENHA_WIFI = "senhaWifi123"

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

def main():
    g = Guest()
    try:
        nota("boot: console MODO TESTE", g.esperar("MODO TESTE", 900))
        # ---- censo de firmware/modulos (fato, dentro do guest) ----
        ok, seg = cmd(g, "echo FW:; ls /lib/firmware 2>/dev/null | head -30; "
                         "echo MRVL:; ls /lib/firmware/mrvl 2>/dev/null | head; "
                         "echo IWL:; ls /lib/firmware/ | grep -i 'iwl\\|ath' | head; "
                         "echo MOD:; find /lib/modules -name 'mwifiex*' -o -name 'mac80211_hwsim*' 2>/dev/null; "
                         "echo NET:; ls /sys/class/net", "FIMCENSO", 180)
        print("CENSO:", seg[-1800:], flush=True)
        nota("censo coletado", ok)
        # ---- tela de login: estado sem conexao ----
        time.sleep(30)
        nota("screenshot login (sem rede)", shot(g, "wifi-login-semrede"))
        # ---- GUI: abrir Configurar Wi-Fi ----
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 330, CY + 363), "FW1")
        time.sleep(4)
        nota("screenshot tela Wi-Fi", shot(g, "wifi-tela-config"))
        # ---- preencher SSID e senha ----
        CY3 = 220
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 230, CY3 + 122), "FW2")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool type --delay 60 '%s'" % SSID, "FW3")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 230, CY3 + 194), "FW4")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool type --delay 60 '%s'" % SENHA_WIFI, "FW5")
        time.sleep(1)
        nota("screenshot Wi-Fi preenchida", shot(g, "wifi-tela-preenchida"))
        # ---- Conectar (sem wlan0: erro honesto) ----
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 45, CY3 + 279), "FW6")
        time.sleep(25)  # wifi.sh espera a interface ate ~10 s e volta
        nota("screenshot login pos-erro Wi-Fi", shot(g, "wifi-login-erro"))
        ok, seg = cmd(g, "cat /opt/propria/dados/.config/terminal.conf; echo ---; "
                         "cat /opt/propria/rede-estado.tmp", "FIMCONF", 60)
        print("CONF:", seg[-800:], flush=True)
        nota("terminal.conf ganhou wifi_ssid", "wifi_ssid=" + SSID in seg)
        nota("terminal.conf ganhou wifi_senha", "wifi_senha=" + SENHA_WIFI in seg)
        nota("servidor preservado no conf", "servidor=10.99.0.2" in seg)
        nota("estado = erro sem interface", "sem-interface" in seg or "nao encontrada" in seg)
        # ---- hwsim: radios virtuais ----
        ok, seg = cmd(g, "modprobe mac80211_hwsim radios=2 2>&1; sleep 3; ls /sys/class/net", "FIMHSIM", 120)
        print("HWSIM:", seg[-600:], flush=True)
        nota("hwsim criou wlan0/wlan1", "wlan0" in seg and "wlan1" in seg)
        # ---- AP WPA2 na wlan1 (processo renomeado p/ nao morrer
        #      no killall do wifi.sh) + DHCP ----
        cmd(g, "cp /usr/sbin/wpa_supplicant /tmp/wpa_ap; mkdir -p /var/run/wpa_ap", "FAP1", 60)
        cmd(g, "printf '%s\\n' 'country=US' 'ctrl_interface=/var/run/wpa_ap' 'network={' "
               "'ssid=\"RedeTeste\"' 'mode=2' 'frequency=2437' 'psk=\"senhaWifi123\"' "
               "'key_mgmt=WPA-PSK' 'proto=RSN' 'pairwise=CCMP' '}' > /tmp/ap.conf; cat /tmp/ap.conf", "FAP2", 60)
        cmd(g, "ip link set wlan1 up; /tmp/wpa_ap -B -i wlan1 -c /tmp/ap.conf -P /tmp/ap.pid >>/tmp/ap.log 2>&1; "
               "sleep 3; ip addr add 192.168.77.1/24 dev wlan1; tail -3 /tmp/ap.log; "
               "i=0; while [ $i -lt 45 ]; do st=$(wpa_cli -p /var/run/wpa_ap status 2>/dev/null | grep '^wpa_state'); "
               "echo AP-ESTADO: $st; [ \"$st\" != 'wpa_state=SCANNING' ] && [ -n \"$st\" ] && break; "
               "sleep 2; i=$((i+1)); done", "FAP3", 240)
        cmd(g, "printf '%s\\n' 'start 192.168.77.10' 'end 192.168.77.20' 'interface wlan1' "
               "'option subnet 255.255.255.0' 'option router 192.168.77.1' "
               "'lease_file /tmp/udhcpd.leases' > /tmp/udhcpd.conf; touch /tmp/udhcpd.leases; "
               "busybox --list | grep -x udhcpd; busybox udhcpd /tmp/udhcpd.conf; sleep 2; "
               "ps | grep [u]dhcpd | head -2", "FAP4", 120)
        # ---- wifi.sh conectar (codigo de producao) ----
        ok, seg = cmd(g, "/opt/propria/sistema/wifi.sh conectar; echo ---; "
                         "wpa_cli -i wlan0 status 2>/dev/null | grep -E 'wpa_state|^ssid|ip_address'; "
                         "ip -4 addr show wlan0 | grep inet; "
                         "MAC0=$(cat /sys/class/net/wlan0/address); echo MAC0=$MAC0; "
                         "wpa_cli -p /var/run/wpa_ap all_sta 2>/dev/null | head -8; "
                         "cat /tmp/udhcpd.leases | od -c | grep -A0 '192' | head -2; "
                         "ping -I wlan0 -c 3 -W 3 192.168.77.1 | tail -2",
                      "FIMWIFI", 240)
        print("WIFI:", seg[-1800:], flush=True)
        nota("wifi.sh: WIFIOK", "WIFIOK:" in seg)
        nota("associacao WPA2 COMPLETED", "wpa_state=COMPLETED" in seg)
        nota("DHCP: endereco 192.168.77.x", "192.168.77." in seg and "inet 192.168.77" in seg)
        nota("AP ve a estacao associada (all_sta)", "dot11RSNAStatsSTAAddress" in seg or "flags=" in seg)
        nota("ping pela wlan0 ao AP", "0% packet loss" in seg and "100% packet loss" not in seg)
        # prova L3 pelo ar mesmo se o servidor DHCP do harness
        # faltar: IP estatico pos-associacao e ping forcado na wlan0
        ok, seg3 = cmd(g, "ip addr add 192.168.77.10/24 dev wlan0 2>/dev/null; "
                          "ping -I wlan0 -c 3 -W 3 192.168.77.1 | tail -2; "
                          "dmesg | grep -E 'wlan0: (authenticated|associated)' | tail -2", "FIML3", 120)
        print("L3:", seg3[-700:], flush=True)
        nota("trafego L3 pelo ar (ping via wlan0)", "0% packet loss" in seg3 and "100% packet loss" not in seg3)
        nota("dmesg: authenticated+associated", "authenticated" in seg3 and "associated" in seg3)
        # a tela de login rele o estado ao ser recriada: derruba a
        # app e o laco do xinitrc a relanca em ~2 s
        cmd(g, "pkill -f terminal_login.propria; sleep 1; echo RELANCA", "FIMREL", 60)
        time.sleep(30)
        nota("screenshot login (Wi-Fi conectado)", shot(g, "wifi-login-conectado"))
        ok, seg = cmd(g, "cat /opt/propria/rede-estado.tmp", "FIMEST", 60)
        nota("rede-estado.tmp = wifi com ip", seg.replace("\r", "").find("wifi|RedeTeste|ip:192.168.77") >= 0)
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
        nota("screenshot login pos-reboot", shot(g2, "wifi-login-reboot"))
    finally:
        g2.desligar()
    ok_n = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO WIFI: %d/%d ===" % (ok_n, len(resultados)), flush=True)
    with open(os.path.join(BASE, "logs", "aceite-wifi.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO WIFI: %d/%d ===\n" % (ok_n, len(resultados)))

if __name__ == "__main__":
    main()
