#!/usr/bin/env python3
# build106 - Fase 2: sistema atualizado (pos-reboot da Fase 1).
# Provas:
#  A) versoes aplicadas pelo OTA (motor 9.6, desktop 9.4.0,
#     apps 9.3.3, shell 9.5.4, servicos 9.4.2) + amixer presente.
#  B) instalador: cenario que matava no hardware real (arquivo
#     /tmp/rede-conectar.out PRE-EXISTENTE com WIFIOK + Wi-Fi ja
#     conectado + Continuar sem reconectar + espera >= 6 s),
#     fluxo conectando na hora, e regressao do cabo.
#  C) bandeja: barra e os 5 popups (Wi-Fi, Som, USB, Brilho,
#     Desempenho) com cliques reais e screenshots.
import functools
import http.server
import os
import socket
import subprocess
import sys
import threading
import time

sys.path.insert(0, "/home/hatch/workspace/propria-os/build104")
sys.path.insert(0, "/home/hatch/workspace/propria-os/build106")
sys.argv = [sys.argv[0], "/dev/null"]  # testar_desktop104 le argv[1]
from testar_instalador93 import nota, resultados, ppm2png, \
    _kernel_da_imagem
from testar_desktop104 import esperar_x

B104 = "/home/hatch/workspace/propria-os/build104"
BASE = "/home/hatch/workspace/propria-os/build106"
BOOT = os.path.join(BASE, "boot106.img")
DISCO_D = os.path.join(B104, "disco-d.img")
USB = os.path.join(BASE, "fixture", "usb106.img")
WIFISENHA = "senhaWifi123"


class Guest106:
    """GuestDesk (build104) + intel-hda + pendrive USB."""

    def __init__(self, discos, nome):
        self.ser = os.path.join(BASE, "ser-%s.sock" % nome)
        self.mon = os.path.join(BASE, "mon-%s.sock" % nome)
        self.qmp = os.path.join(BASE, "qmp-%s.sock" % nome)
        for p in (self.ser, self.mon, self.qmp):
            if os.path.exists(p):
                os.unlink(p)
        cmd = ["/home/hatch/workspace/tools/qemu",
               "-m", os.environ.get("RAM_TESTE", "4096"),
               "-display", "none",
               "-vga", "none",
               "-device", "VGA,vgamem_mb=64,xres=1920,yres=1080",
               "-device", "intel-hda", "-device", "hda-duplex",
               "-usb", "-device", "usb-tablet",
               "-drive", "if=none,id=usbstick,format=raw,file=" + USB,
               "-device", "usb-storage,drive=usbstick",
               "-serial", "unix:%s,server,nowait" % self.ser,
               "-monitor", "unix:%s,server,nowait" % self.mon,
               "-qmp", "unix:%s,server,nowait" % self.qmp,
               "-no-reboot"]
        k = _kernel_da_imagem(discos[0])
        if k:
            cmd += ["-kernel", k[0], "-initrd", k[1],
                    "-append", "modules=loop,squashfs,sd-mod,"
                    "usb-storage quiet"]
        for i, d in enumerate(discos):
            cmd += ["-drive", "file=%s,format=raw,if=ide,index=%d"
                    % (d, i)]
        cmd += ["-boot", "order=c"]
        self._errf = open(os.path.join(BASE, "logs",
                                       "qemu-%s.err" % nome), "wb")
        self.qemu = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                                     stderr=self._errf)
        self.sock = None
        for _ in range(100):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(self.ser)
                s.settimeout(2)
                self.sock = s
                break
            except OSError:
                time.sleep(0.2)
        if self.sock is None:
            raise RuntimeError("serial nao conectou")
        self.buf = []
        self.lock = threading.Lock()
        self.mlock = threading.Lock()
        self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()
        self.msock = None
        for _ in range(100):
            try:
                m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                m.connect(self.mon)
                m.settimeout(2)
                self.msock = m
                break
            except OSError:
                time.sleep(0.2)

    def _leitor(self):
        while self.vivo:
            try:
                b = self.sock.recv(4096)
                if not b:
                    break
                with self.lock:
                    self.buf.append(b.decode("utf-8", "replace"))
            except (socket.timeout, TimeoutError):
                continue
            except OSError:
                break

    def texto(self):
        with self.lock:
            return "".join(self.buf)

    def esperar(self, trecho, timeout, desde=0):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto()[desde:]:
                return True
            if self.qemu.poll() is not None:
                return False
            time.sleep(0.5)
        return False

    def enviar(self, s):
        self.sock.sendall((s + "\n").encode())

    def monitor(self, cmd):
        with self.mlock:
            self.msock.sendall((cmd + "\n").encode())
            time.sleep(0.4)
            try:
                self.msock.recv(65536)
            except (socket.timeout, TimeoutError):
                pass

    def screendump(self, ppm):
        self.monitor("screendump " + ppm)
        time.sleep(1)

    def desligar(self):
        try:
            self.enviar("poweroff")
        except OSError:
            pass
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 90:
            time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None:
            self.qemu.kill()


def dump(g, nome):
    ppm = os.path.join(BASE, "logs", nome + ".ppm")
    g.screendump(ppm)
    ppm2png(ppm, os.path.join(BASE, "logs", nome + ".png"))
    print("DUMP", nome, flush=True)


def clicar_abs(g, x, y, espera=2):
    g.enviar("DISPLAY=:0 python3 /tmp/clicar.py %d %d" % (x, y))
    time.sleep(espera)


def janelas(g):
    d0 = len(g.texto())
    g.enviar("DISPLAY=:0 python3 /tmp/janelas.py; echo JANFIM")
    if not g.esperar("JANFIM", 60, d0):
        return []
    seg = g.texto()[d0:]
    res = []
    for linha in seg.splitlines():
        partes = linha.strip().split(None, 4)
        if len(partes) == 5 and partes[0].lstrip("-").isdigit():
            res.append((int(partes[0]), int(partes[1]),
                        int(partes[2]), int(partes[3]), partes[4]))
    return res


def achar(g, trecho):
    for j in janelas(g):
        if trecho in j[4]:
            return j
    return None


def esperar_janela(g, trecho, timeout=300):
    ini = time.time()
    while time.time() - ini < timeout:
        j = achar(g, trecho)
        if j:
            return j
        time.sleep(8)
    return None


def serial(g, cmd, marca, timeout=120):
    d0 = len(g.texto())
    g.enviar(cmd + "; echo " + marca)
    g.esperar(marca, timeout, d0)
    return g.texto()[d0:]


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


def lancar_instalador(g):
    g.enviar("DISPLAY=:0 sh -c 'cd /opt/propria && nohup "
             "./propria-c apps/instalador.propria "
             ">/tmp/gui.log 2>&1 &'; echo GUILANCADO")
    g.esperar("GUILANCADO", 30)
    return esperar_janela(g, "Instalar o Propria OS", 120)


def fechar_instalador(g, jan, bx, by):
    # clica no botao Cancelar/Fechar da tela atual (coords internas)
    if jan:
        clicar_abs(g, jan[0] + bx, jan[1] + by, 3)
    time.sleep(2)
    serial(g, "pkill -f 'instalador.propri[a]'; echo MATEIINST",
           "MATEIINST", 60)


def proc_instalador(g):
    seg = serial(g, "pgrep -f instalador.propria | head -1; "
                 "grep -c 'elemento invalido' /tmp/gui.log; "
                 "tail -1 /tmp/gui.log", "PROCST", 60)
    linhas = [l.strip() for l in seg.splitlines() if l.strip()]
    vivo = any(l.isdigit() for l in linhas)
    return vivo, seg


def ap_no_ar(g):
    seg = serial(g,
                 "modprobe mac80211_hwsim radios=2; sleep 3; "
                 "ip link set wlan0 address 02:00:00:00:00:01 "
                 "2>/dev/null; "
                 "ip link set wlan1 address 02:00:00:00:00:02 "
                 "2>/dev/null; "
                 "printf 'ctrl_interface=/var/run/wpa_supplicant\\n"
                 "network={\\n  ssid=\"RedeTeste\"\\n"
                 "  psk=\"" + WIFISENHA + "\"\\n  mode=2\\n"
                 "  frequency=2437\\n  key_mgmt=WPA-PSK\\n}\\n' "
                 "> /tmp/ap.conf; chmod 600 /tmp/ap.conf; "
                 "wpa_supplicant -B -i wlan1 -c /tmp/ap.conf "
                 ">>/tmp/ap.log 2>&1; sleep 2; "
                 "ip addr add 192.168.77.1/24 dev wlan1; "
                 "printf 'start 192.168.77.10\\nend 192.168.77.20\\n"
                 "interface wlan1\\nlease_file /tmp/leases\\n' "
                 "> /tmp/udhcpd.conf; udhcpd /tmp/udhcpd.conf; "
                 "sleep 1; ls /sys/class/net/", "FIMAP", 180)
    print("AP:", seg[-400:], flush=True)
    nota("hwsim criou wlan0 e wlan1",
         "wlan0" in seg and "wlan1" in seg)


def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8898),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = Guest106([BOOT, DISCO_D], "s2")
    try:
        nota("boot (propria>)", g.esperar("propria> ", 1500))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 300))
        time.sleep(2)
        # ---------- A) versoes aplicadas ----------
        seg = serial(g, "/opt/propria/propria-c --versao; "
                     "for c in motor desktop apps shell servicos; "
                     "do echo -n \"$c=\"; "
                     "cat /opt/propria/componentes/$c/versao.txt; "
                     "done; amixer --version | head -1; "
                     "xinput --version", "VERSFIM", 120)
        print("VERSOES:", seg[-700:], flush=True)
        nota("motor 9.6 aplicado", "9.6" in seg)
        nota("desktop 9.4.0 aplicado", "desktop=9.4.0" in seg)
        nota("apps 9.3.4 aplicado (fixture v11)", "apps=9.3.4" in seg)
        nota("shell 9.5.4 aplicado", "shell=9.5.4" in seg)
        nota("servicos 9.4.2 aplicado", "servicos=9.4.2" in seg)
        nota("amixer presente (servicos)", "amixer" in seg)
        seg = serial(g, "wget -q -O /tmp/clicar.py "
                     "http://10.0.2.2:8898/clicar.py; "
                     "wget -q -O /tmp/janelas.py "
                     "http://10.0.2.2:8898/janelas.py; "
                     "ls /tmp/clicar.py /tmp/janelas.py",
                     "FETCHOK", 180)
        nota("helpers no guest", "janelas.py" in seg)
        nota("servidor X no ar", esperar_x(g))
        g.enviar("chvt 7; echo CHVTOK")
        g.esperar("CHVTOK", 30)
        # ---------- fixtures: som, backlight, wifi, usb ----------
        seg = serial(g, "modprobe snd_hda_intel 2>/dev/null; "
                     "sleep 2; amixer get Master | head -4",
                     "SOMFIM", 120)
        print("SOM:", seg[-400:], flush=True)
        nota("amixer le o Master (intel-hda)", "%" in seg)
        seg = serial(g, "ls /sys/class/backlight/; echo BLFIM",
                     "BLFIM", 60)
        tem_bl = "intel" in seg or "acpi" in seg or "backlight" in seg
        print("BACKLIGHT ls:", seg[-200:], flush=True)
        if "BLFIM" in seg and "cannot" not in seg:
            seg = serial(g, "mount -t tmpfs none "
                         "/sys/class/backlight && "
                         "mkdir -p /sys/class/backlight/"
                         "intel_backlight && "
                         "echo 255 > /sys/class/backlight/"
                         "intel_backlight/max_brightness && "
                         "echo 120 > /sys/class/backlight/"
                         "intel_backlight/brightness && "
                         "cat /sys/class/backlight/intel_backlight/"
                         "brightness", "BL2FIM", 60)
            nota("backlight falso montado (120/255)",
                 "120" in seg)
        ap_no_ar(g)
        seg = serial(g, "printf 'ssid=RedeTeste\\nsenha=" +
                     WIFISENHA + "\\n' > /tmp/conectar.txt; "
                     "chmod 600 /tmp/conectar.txt; "
                     "/opt/propria/sistema/rede.sh conectar "
                     "/tmp/conectar.txt; "
                     "cat /tmp/rede-conectar.out", "CONECTFIM",
                     300)
        print("CONECTAR:", seg[-400:], flush=True)
        nota("Wi-Fi conectado via rede.sh (WIFIOK)",
             "WIFIOK:" in seg)
        seg = serial(g, "mkdir -p /media/usb106; "
                     "mount /dev/sdc /media/usb106; "
                     "grep usb106 /proc/mounts", "USBFIM", 120)
        nota("pendrive USB montado em /media/usb106",
             "/media/usb106" in seg)
        # sessao nova p/ a bandeja nascer com backlight
        serial(g, "pkill -f 'desktop_sess[a]o'; echo MATEIDesk",
               "MATEIDesk", 60)
        time.sleep(25)
        dump(g, "106-barra")
        # ---------- B) instalador: cenario assassino ----------
        jan = lancar_instalador(g)
        nota("instalador abriu (tela 1)", jan is not None)
        if jan:
            clicar_abs(g, jan[0] + 109, jan[1] + 345, 4)
            jan = esperar_janela(g, "- disco", 120)
            nota("tela de discos", jan is not None)
            clicar_abs(g, jan[0] + 124, jan[1] + 83, 6)
            clicar_abs(g, jan[0] + 72, jan[1] + 363, 4)
            jan = esperar_janela(g, "- rede", 120)
            nota("tela de rede", jan is not None)
            clicar_abs(g, jan[0] + 250, jan[1] + 171, 4)
            jan = esperar_janela(g, "- Wi-Fi", 180)
            nota("tela de Wi-Fi (stale WIFIOK presente)",
                 jan is not None)
            time.sleep(6)  # >= 3 tiques do poll com a tela aberta
            dump(g, "106-inst-t9-stale")
            clicar_abs(g, jan[0] + 72, jan[1] + 401, 2)
            # A ESPERA QUE A BUILD104 NAO FEZ: >= 6 s (uso 12)
            time.sleep(12)
            jan3 = achar(g, "- particoes")
            vivo, segp = proc_instalador(g)
            print("PROCST killer:", segp[-400:], flush=True)
            nota("KILLER: instalador VIVO >= 12 s apos Continuar",
                 vivo)
            nota("KILLER: tela de particoes visivel",
                 jan3 is not None)
            nota("KILLER: sem 'elemento invalido' no log",
                 "elemento invalido" not in segp)
            dump(g, "106-inst-killer-ok")
            fechar_instalador(g, jan3, 240, 407)
        # ---------- B2) instalador: conectando na hora ----------
        serial(g, "wpa_cli -i wlan0 terminate 2>/dev/null; "
                 "ip addr flush dev wlan0 2>/dev/null; "
                 "rm -f /tmp/rede-conectar.out; "
                 "ls /tmp/rede-conectar.out", "DESCONFIM", 60)
        jan = lancar_instalador(g)
        if jan:
            clicar_abs(g, jan[0] + 109, jan[1] + 345, 4)
            jan = esperar_janela(g, "- disco", 120)
            clicar_abs(g, jan[0] + 124, jan[1] + 83, 6)
            clicar_abs(g, jan[0] + 72, jan[1] + 363, 4)
            jan = esperar_janela(g, "- rede", 120)
            clicar_abs(g, jan[0] + 250, jan[1] + 171, 4)
            jan = esperar_janela(g, "- Wi-Fi", 240)
            time.sleep(10)  # escaneamento
            dump(g, "106-inst-t9-lista")
            clicar_abs(g, jan[0] + 124, jan[1] + 61, 2)
            clicar_abs(g, jan[0] + 150, jan[1] + 238, 1)
            digitar(g, WIFISENHA)
            clicar_abs(g, jan[0] + 426, jan[1] + 237, 2)
            time.sleep(35)
            dump(g, "106-inst-t9-conectado")
            clicar_abs(g, jan[0] + 72, jan[1] + 401, 2)
            time.sleep(12)
            jan3 = achar(g, "- particoes")
            vivo, segp = proc_instalador(g)
            nota("FRESH: instalador VIVO apos conectar+Continuar",
                 vivo)
            nota("FRESH: tela de particoes visivel",
                 jan3 is not None)
            dump(g, "106-inst-fresh-ok")
            fechar_instalador(g, jan3, 240, 407)
        # ---------- B3) instalador: regressao cabo ----------
        jan = lancar_instalador(g)
        if jan:
            clicar_abs(g, jan[0] + 109, jan[1] + 345, 4)
            jan = esperar_janela(g, "- disco", 120)
            clicar_abs(g, jan[0] + 124, jan[1] + 83, 6)
            clicar_abs(g, jan[0] + 72, jan[1] + 363, 4)
            jan = esperar_janela(g, "- rede", 120)
            clicar_abs(g, jan[0] + 79, jan[1] + 171, 3)
            clicar_abs(g, jan[0] + 72, jan[1] + 363, 2)
            time.sleep(10)
            jan3 = achar(g, "- particoes")
            vivo, segp = proc_instalador(g)
            nota("CABO: instalador VIVO na tela de particoes",
                 vivo and jan3 is not None)
            dump(g, "106-inst-cabo-ok")
            fechar_instalador(g, jan3, 240, 407)
        # ---------- C) bandeja ----------
        time.sleep(5)
        dump(g, "106-barra2")
        # Wi-Fi
        clicar_abs(g, 1303, 1060, 4)
        jan = esperar_janela(g, "Wi-Fi", 120)
        nota("popup Wi-Fi abriu", jan is not None)
        time.sleep(12)  # escanear
        dump(g, "106-tray-wifi")
        if jan:
            clicar_abs(g, jan[0] + 100, jan[1] + 73, 2)
            clicar_abs(g, jan[0] + 170, jan[1] + 106, 1)
            digitar(g, WIFISENHA)
            clicar_abs(g, jan[0] + 318, jan[1] + 102, 2)
            time.sleep(30)
            dump(g, "106-tray-wifi-conectado")
            clicar_abs(g, jan[0] + 56, jan[1] + 145, 3)
        # Som
        clicar_abs(g, 1448, 1060, 4)
        jan = esperar_janela(g, "Som", 120)
        nota("popup Som abriu", jan is not None)
        dump(g, "106-tray-som")
        if jan:
            clicar_abs(g, jan[0] + 262, jan[1] + 97, 3)
            dump(g, "106-tray-som-mais")
            clicar_abs(g, jan[0] + 164, jan[1] + 97, 3)
            dump(g, "106-tray-som-mudo")
            clicar_abs(g, jan[0] + 56, jan[1] + 139, 3)
        # USB
        clicar_abs(g, 1528, 1060, 4)
        jan = esperar_janela(g, "USB", 120)
        nota("popup USB abriu", jan is not None)
        dump(g, "106-tray-usb")
        if jan:
            clicar_abs(g, jan[0] + 100, jan[1] + 73, 3)
            time.sleep(2)
            seg = serial(g, "grep usb106 /proc/mounts; "
                         "echo EJETFIM", "EJETFIM", 60)
            nota("USB ejetado com seguranca (desmontou)",
                 "/media/usb106" not in seg)
            dump(g, "106-tray-usb-ejetado")
            clicar_abs(g, jan[0] + 56, jan[1] + 117, 3)
        # Brilho
        clicar_abs(g, 1608, 1060, 4)
        jan = esperar_janela(g, "Brilho", 60)
        nota("popup Brilho abriu", jan is not None)
        if jan:
            dump(g, "106-tray-brilho")
            clicar_abs(g, jan[0] + 186, jan[1] + 95, 3)
            seg = serial(g, "cat /sys/class/backlight/"
                         "intel_backlight/brightness",
                         "BRILHOFIM", 60)
            nota("brilho subiu p/ 145 (56%)", "145" in seg)
            dump(g, "106-tray-brilho-mais")
            clicar_abs(g, jan[0] + 56, jan[1] + 135, 3)
        # Desempenho
        clicar_abs(g, 1688, 1060, 4)
        jan = esperar_janela(g, "Desempenho", 120)
        nota("popup Desempenho abriu", jan is not None)
        dump(g, "106-tray-modo")
        if jan:
            clicar_abs(g, jan[0] + 180, jan[1] + 77, 3)
            seg = serial(g, "grep desempenho /opt/propria/"
                         "dados/.config/ux.conf; "
                         "cat /sys/devices/system/cpu/cpu0/"
                         "cpufreq/scaling_governor 2>/dev/null",
                         "ECOFIM", 60)
            print("ECO:", seg[-300:], flush=True)
            nota("ECO persistido no ux.conf",
                 "desempenho=eco" in seg)
            dump(g, "106-tray-modo-eco")
            clicar_abs(g, jan[0] + 56, jan[1] + 143, 3)
        dump(g, "106-barra-final")
        seg = serial(g, "ls /tmp/apps/; echo APPSFIM", "APPSFIM",
                     60)
        print("LOGS /tmp/apps:", seg[-300:], flush=True)
        with open(os.path.join(BASE, "logs",
                               "logs-sistema106.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()


if __name__ == "__main__":
    main()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO SISTEMA106: %d/%d" % (ok, len(resultados)),
          flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
