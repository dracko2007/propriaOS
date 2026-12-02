#!/usr/bin/env python3
# Aceite adicional 9.1.1: a sessao live da ISO ja sai ajustada a
# resolucao real (Propria UX embutido: desktop 9.2.2 + motor 9.4).
# Boota a ISO de PRODUCAO em QEMU com a VGA em 1920x1080 e em
# 1366x768 (propriedades xres/yres do dispositivo VGA = modo
# preferido do EDID) e captura screendumps do desktop: a barra
# tem de aparecer INTEIRA no rodape, com o botao Iniciar a
# esquerda e o relogio a direita, sem corte. Os PNGs sao lidos
# pelo agente (a prova e visual, nao o processo).
import os
import socket
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import ppm2png

BASE = "/home/hatch/workspace/propria-os/build101"
ISO = "/home/hatch/workspace/propria-os/propria-os-9.1.1.iso"


class GuestISO:
    def __init__(self, nome, xres, yres):
        self.ser = os.path.join(BASE, "ser-%s.sock" % nome)
        self.mon = os.path.join(BASE, "mon-%s.sock" % nome)
        for p in (self.ser, self.mon):
            if os.path.exists(p):
                os.unlink(p)
        cmd = ["/home/hatch/workspace/tools/qemu", "-m", "2048",
               "-display", "none",
               "-device", "VGA,vgamem_mb=64,xres=%d,yres=%d"
               % (xres, yres),
               "-usb", "-device", "usb-tablet",
               "-serial", "unix:%s,server,nowait" % self.ser,
               "-monitor", "unix:%s,server,nowait" % self.mon,
               "-cdrom", ISO, "-boot", "order=d", "-no-reboot"]
        self.qemu = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL)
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
        self.buf = []
        self.lock = threading.Lock()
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

    def esperar(self, trecho, timeout):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto():
                return True
            if self.qemu.poll() is not None:
                return False
            time.sleep(0.5)
        return False

    def monitor(self, cmd):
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
        self.vivo = False
        if self.qemu.poll() is None:
            self.qemu.kill()


def dimensoes(ppm):
    with open(ppm, "rb") as f:
        cab = f.read(64).split()
    # P6 <largura> <altura> <maxval>
    return int(cab[1]), int(cab[2])


def rodar(nome, xres, yres, espera_desktop=150):
    print("=== ISO a %dx%d" % (xres, yres), flush=True)
    g = GuestISO(nome, xres, yres)
    try:
        ok = g.esperar("propria> ", 600)
        print("shell propria:", ok, flush=True)
        # o desktop sobe pelo 90-desktop.start; da tempo de X +
        # sessao UX desenharem a barra
        time.sleep(espera_desktop)
        ppm = os.path.join(BASE, "res-%s.ppm" % nome)
        g.screendump(ppm)
        png = os.path.join(BASE, "res-%s.png" % nome)
        ppm2png(ppm, png)
        dim = dimensoes(ppm)
        print("framebuffer:", dim, "esperado:", (xres, yres),
              flush=True)
        with open(os.path.join(BASE, "logs-res-%s.txt" % nome),
                  "w") as f:
            f.write(g.texto())
        return dim
    finally:
        g.desligar()


if __name__ == "__main__":
    d1 = rodar("1080p", 1920, 1080)
    d2 = rodar("768p", 1366, 768)
    print("RESULTADO RESOLUCAO: 1920x1080 ->", d1,
          "; 1366x768 ->", d2, flush=True)
