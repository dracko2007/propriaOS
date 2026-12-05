#!/usr/bin/env python3
# Diagnostico GUI: a conf gerada muda quando a senha invalida
# vem pela GUI (etapa 3 -> Conectar)? md5 antes/depois +
# cat integral nos dois momentos.
import os, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build110-terminal"
IMG = os.path.join(BASE, "scratch", "teste-wifi.img")
SER = os.path.join(BASE, "ser-diag3.sock")
MON = os.path.join(BASE, "mon-diag3.sock")
CX, CY = 410, 185
CY3 = 220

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

def main():
    g = Guest()
    try:
        assert g.esperar("MODO TESTE", 900)
        cmd(g, "sed -i 's/^wifi_senha=.*/wifi_senha=senhaWifi123/' /opt/propria/dados/.config/terminal.conf; "
               "grep wifi_senha /opt/propria/dados/.config/terminal.conf", "GD0", 60)
        cmd(g, "modprobe mac80211_hwsim radios=2; sleep 3; "
               "ip link set wlan0 address 02:00:00:00:00:01 2>/dev/null; "
               "ip link set wlan1 address 02:00:00:00:00:02 2>/dev/null; ls /sys/class/net", "GD1", 120)
        cmd(g, "cp /usr/sbin/wpa_supplicant /tmp/wpa_ap; mkdir -p /var/run/wpa_ap", "GD2", 60)
        cmd(g, "printf '%s\\n' 'country=US' 'ctrl_interface=/var/run/wpa_ap' 'network={' "
               "'ssid=\"RedeTeste\"' 'mode=2' 'frequency=2437' 'psk=\"senhaWifi123\"' "
               "'key_mgmt=WPA-PSK' 'proto=RSN' 'pairwise=CCMP' '}' > /tmp/ap.conf", "GD3", 60)
        cmd(g, "ip link set wlan1 up; /tmp/wpa_ap -B -i wlan1 -c /tmp/ap.conf -P /tmp/ap.pid >>/tmp/ap.log 2>&1; "
               "sleep 3; ip addr add 192.168.77.1/24 dev wlan1; "
               "nohup /usr/sbin/dhcp-teste > /tmp/dhcp.log 2>&1 & "
               "i=0; while [ $i -lt 45 ]; do st=$(wpa_cli -p /var/run/wpa_ap status 2>/dev/null | grep '^wpa_state'); "
               "echo AP-ESTADO: $st; [ \"$st\" != 'wpa_state=SCANNING' ] && [ -n \"$st\" ] && break; "
               "sleep 2; i=$((i+1)); done", "GD4", 240)
        ok, seg = cmd(g, "/opt/propria/sistema/wifi.sh conectar; "
                         "md5sum /tmp/wpa_supplicant.conf", "GD5", 300)
        print("ANTES:", seg[-300:], flush=True)
        # GUI: Configurar Wi-Fi -> senha curta -> Conectar
        time.sleep(20)
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 330, CY + 363), "GD6")
        time.sleep(4)
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 230, CY3 + 194), "GD7")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool key --repeat 80 BackSpace", "GD8")
        cmd(g, "DISPLAY=:0 xdotool type --delay 60 'curta'", "GD9")
        time.sleep(1)
        cmd(g, "DISPLAY=:0 xdotool mousemove %d %d click 1" % (CX + 45, CY3 + 279), "GD10")
        time.sleep(10)
        ok, seg = cmd(g, "cat /opt/propria/rede-estado.tmp; echo ---; "
                         "md5sum /tmp/wpa_supplicant.conf; cat /tmp/wpa_supplicant.conf", "GD11", 60)
        print("DEPOIS:", seg[-800:], flush=True)
    finally:
        g.desligar()

if __name__ == "__main__":
    main()
