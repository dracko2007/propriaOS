#!/usr/bin/env python3
# Depuracao hwsim: sobe AP e cliente passo a passo, imprimindo tudo.
import os, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99wifi"
IMG = os.path.join(BASE, "teste-wifi.img")
SER = os.path.join(BASE, "ser-dbg.sock")
MON = os.path.join(BASE, "mon-dbg.sock")

for p in (SER, MON):
    if os.path.exists(p): os.unlink(p)
qemu = subprocess.Popen([
    "/home/hatch/workspace/tools/qemu", "-m", "1024", "-smp", "1",
    "-hda", IMG, "-boot", "order=c", "-display", "none",
    "-accel", "tcg,tb-size=128",
    "-serial", f"unix:{SER},server,nowait",
    "-monitor", f"unix:{MON},server,nowait",
    "-nic", "none", "-no-reboot",
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
sock = None
for _ in range(100):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(SER); s.settimeout(2); sock = s; break
    except OSError: time.sleep(0.2)
buf = []; lock = threading.Lock(); vivo = [True]
def leitor():
    while vivo[0]:
        try:
            b = sock.recv(4096)
            if not b: break
            with lock: buf.append(b.decode("utf-8", "replace"))
        except (socket.timeout, TimeoutError): continue
        except OSError: break
threading.Thread(target=leitor, daemon=True).start()
def texto():
    with lock: return "".join(buf)
def esperar(trecho, timeout, desde=0):
    ini = time.time()
    while time.time() - ini < timeout:
        if trecho in texto()[desde:]: return True
        if qemu.poll() is not None: return False
        time.sleep(0.5)
    return False
def cmd(c, marcador, timeout=120):
    antes = len(texto())
    sock.sendall((c + "; echo; echo " + marcador + "\n").encode())
    esperar("\n" + marcador, timeout, antes)
    seg = texto()[antes:].replace("\r\n", "\n")
    print("### %s\n%s\n" % (marcador, seg[-1600:]), flush=True)
    return seg

try:
    print("boot...", flush=True)
    esperar("MODO TESTE", 900)
    cmd("modprobe mac80211_hwsim radios=2 2>&1; sleep 3; ls /sys/class/net; "
        "cat /sys/class/net/wlan0/address /sys/class/net/wlan1/address", "D1", 120)
    cmd("ip link set wlan0 address 02:00:00:00:00:01 2>&1; ip link set wlan1 address 02:00:00:00:00:02 2>&1; "
        "cat /sys/class/net/wlan0/address /sys/class/net/wlan1/address", "D2", 60)
    cmd("cp /usr/sbin/wpa_supplicant /tmp/wpa_ap; mkdir -p /var/run/wpa_ap; "
        "printf '%s\\n' 'country=US' 'ctrl_interface=/var/run/wpa_ap' 'network={' "
        "'ssid=\"RedeTeste\"' 'mode=2' 'frequency=2437' 'psk=\"senhaWifi123\"' "
        "'key_mgmt=WPA-PSK' 'proto=RSN' 'pairwise=CCMP' '}' > /tmp/ap.conf; cat /tmp/ap.conf", "D3", 60)
    cmd("ip link set wlan1 up; /tmp/wpa_ap -B -i wlan1 -c /tmp/ap.conf -P /tmp/ap.pid >>/tmp/ap.log 2>&1; "
        "sleep 5; cat /tmp/ap.log; echo ---STATUS---; wpa_cli -p /var/run/wpa_ap status", "D4", 120)
    cmd("ip addr add 192.168.77.1/24 dev wlan1; "
        "printf '%s\\n' 'start 192.168.77.10' 'end 192.168.77.20' 'interface wlan1' "
        "'option subnet 255.255.255.0' 'option router 192.168.77.1' "
        "'lease_file /tmp/udhcpd.leases' > /tmp/udhcpd.conf; touch /tmp/udhcpd.leases; udhcpd /tmp/udhcpd.conf; echo dhcp-ok", "D5", 60)
    cmd("/opt/propria/sistema/wifi.sh conectar; echo ===; wpa_cli -i wlan0 status; "
        "echo ===SCAN===; wpa_cli -i wlan0 scan_results; echo ===APLOG===; tail -5 /tmp/ap.log; "
        "echo ===DMESG===; dmesg | tail -8", "D6", 300)
finally:
    try: sock.sendall(b"poweroff\n")
    except OSError: pass
    ini = time.time()
    while qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
    vivo[0] = False
    if qemu.poll() is None: qemu.kill()
print("=== DEBUG FIM ===", flush=True)
