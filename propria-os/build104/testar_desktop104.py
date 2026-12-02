#!/usr/bin/env python3
# Screenshots do desktop 9.1.2 (build104): boot da combinada de
# teste (boot912, staging com senha definida -> sessao live direta)
# com VGA 1920x1080 (receita da build103). Provas VISUAIS (os PNGs
# sao lidos pela frente, nao pelo driver):
#   912-desk-desktop.png - area de trabalho + barra (Iniciar,
#     botao Janelas, relogio) e o estado do fundo/icones (pcmanfm);
#   912-desk-menu.png    - menu Iniciar aberto, com a secao de
#     energia no rodape (Desligar/Reiniciar/Suspender/Sair);
#   912-desk-janelas.png - popup do botao Janelas com um xterm
#     aberto a partir do menu.
# Uso: testar_desktop104.py <img_boot912>
import functools
import http.server
import os
import socket
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from testar_instalador93 import nota, resultados, ppm2png, \
    _kernel_da_imagem
from testar_gui101 import clicar, dump

BASE = "/home/hatch/workspace/propria-os/build104"
BOOT = sys.argv[1]
INICIAR = (50, 1060)
JANELAS_BTN = (146, 1060)


class GuestDesk:
    """Guest do testar_instalador93 com a VGA trocada pela
    receita 1080p da build103 (vgamem 64 + xres/yres)."""

    def __init__(self, discos, nome):
        self.ser = os.path.join(BASE, "ser-%s.sock" % nome)
        self.mon = os.path.join(BASE, "mon-%s.sock" % nome)
        self.qmp = os.path.join(BASE, "qmp-%s.sock" % nome)
        for p in (self.ser, self.mon, self.qmp):
            if os.path.exists(p):
                os.unlink(p)
        cmd = ["/home/hatch/workspace/tools/qemu",
               "-m", os.environ.get("RAM_TESTE", "2048"),
               "-display", "none",
               "-vga", "none",
               "-device", "VGA,vgamem_mb=64,xres=1920,yres=1080",
               "-usb", "-device", "usb-tablet",
               "-serial", "unix:%s,server,nowait" % self.ser,
               "-monitor", "unix:%s,server,nowait" % self.mon,
               "-qmp", "unix:%s,server,nowait" % self.qmp,
               "-no-reboot"]
        self.sem_isolinux = False
        if discos:
            k = _kernel_da_imagem(discos[0])
            if k:
                cmd += ["-kernel", k[0], "-initrd", k[1],
                        "-append", "modules=loop,squashfs,sd-mod,"
                        "usb-storage quiet"]
                self.sem_isolinux = True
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


def esperar_x(g, tentativas=72):
    for _ in range(tentativas):
        d0 = len(g.texto())
        g.enviar("test -S /tmp/.X11-unix/X0 && echo XSIM || "
                 "echo XNAO; echo XFIM")
        if g.esperar("XFIM", 30, d0) and "XSIM" in g.texto()[d0:]:
            return True
        time.sleep(5)
    return False


def dims_ppm(nome):
    p = os.path.join(BASE, nome + ".ppm")
    with open(p, "rb") as f:
        cab = f.read(40).split(b"\n", 2)
    partes = cab[1].split()
    return int(partes[0]), int(partes[1])


def main():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8898),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = GuestDesk([BOOT], "desk")
    try:
        nota("boot live (propria>)", g.esperar("propria> ", 1800))
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 300))
        time.sleep(2)
        d0 = len(g.texto())
        g.enviar("wget -q -O /tmp/clicar.py "
                 "http://10.0.2.2:8898/clicar.py; "
                 "ls /tmp/clicar.py; echo FETCHOK")
        g.esperar("FETCHOK", 180, d0)
        nota("servidor X no ar", esperar_x(g))
        g.enviar("chvt 7; echo CHVTOK")
        g.esperar("CHVTOK", 30)
        time.sleep(240)
        dump(g, "912-desk-desktop")
        w, h = dims_ppm("912-desk-desktop")
        print("FRAMEBUFFER: %dx%d" % (w, h), flush=True)
        nota("framebuffer 1920x1080", (w, h) == (1920, 1080))
        # menu Iniciar aberto
        clicar(g, INICIAR[0], INICIAR[1], 3)
        time.sleep(20)
        dump(g, "912-desk-menu")
        # abre o Terminal pelo ROTULO (linha inteira clicavel)
        clicar(g, 100, 664 + 38 + 16, 6)
        time.sleep(25)
        g.enviar("chvt 7; echo CHVTOK2")
        time.sleep(1)
        dump(g, "912-desk-xterm")
        # popup do botao Janelas
        clicar(g, JANELAS_BTN[0], JANELAS_BTN[1], 3)
        time.sleep(15)
        dump(g, "912-desk-janelas")
        with open(os.path.join(BASE, "logs-desktop104.txt"),
                  "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
        httpd.shutdown()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO DESKTOP104: %d/%d" % (ok, len(resultados)),
          flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()
