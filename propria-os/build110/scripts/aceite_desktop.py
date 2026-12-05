#!/usr/bin/env python3
# Aceite 9.1.3 - regressao live/desktop/instalador (imagem de
# TESTE boot913t = produto + iniciar.sh de diagnostico):
# boot 4096 MB, VGA 1920x1080; versao no shell; desktop
# renderizado (dump LIDO); instalador abre (dump LIDO) e
# navega ate a tela de particoes: o driver espera o arquivo
# logs/click.txt com "x y" (a frente le o dump e decide o
# clique), clica via clicar.py (XTest no guest) e dumpa de
# novo; no fim confere o processo do instalador VIVO.
import base64
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness110 import Guest, nota, resultados, ppm2png, \
    _kernel_da_imagem

BASE = "/home/hatch/workspace/propria-os/build110"
IMG = os.path.join(BASE, "boot913t.img")
CLICK = os.path.join(BASE, "logs", "click.txt")


class GuestDesk(Guest):
    def __init__(self, discos, nome):
        import socket
        import subprocess
        import threading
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
        threading.Thread(target=self._digitador, daemon=True).start()


def dump(g, nome):
    ppm = os.path.join(BASE, "logs", nome + ".ppm")
    g.screendump(ppm)
    ppm2png(ppm, os.path.join(BASE, "logs", nome + ".png"))


def main():
    if os.path.exists(CLICK):
        os.remove(CLICK)
    g = GuestDesk([IMG], "desk")
    try:
        nota("boot live 4096MB ate o shell (propria>)",
             g.esperar("propria> ", 600))
        d0 = len(g.texto())
        g.enviar("versao")
        ok = g.esperar("Propria OS 9.1.3", 30, d0)
        seg = g.texto()[d0:]
        nota("versao responde Propria OS 9.1.3", ok)
        print("VERSAO-SEG:", seg[-400:].replace("\n", " | "),
              flush=True)
        g.enviar("sair")
        nota("MODO TESTE (root)", g.esperar("MODO TESTE", 120))
        with open(os.path.join(BASE, "scripts", "clicar.py"),
                  "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        d0 = len(g.texto())
        g.enviar("echo %s | base64 -d > /tmp/clicar.py; "
                 "echo CLICAR-OK" % b64)
        nota("clicar.py instalado no guest",
             g.esperar("\nCLICAR-OK", 30, d0))
        time.sleep(25)
        g.enviar("chvt 7; echo VT7")
        time.sleep(4)
        dump(g, "913-desk-1")
        nota("screendump do desktop capturado",
             os.path.exists(os.path.join(BASE, "logs",
                                         "913-desk-1.png")))
        g.enviar("DISPLAY=:0 sh -c 'cd /opt/propria && nohup "
                 "./propria-c apps/instalador.propria "
                 ">/tmp/gui.log 2>&1 &'; echo GUILANCADO")
        g.esperar("GUILANCADO", 30)
        time.sleep(15)
        dump(g, "913-inst-1")
        nota("screendump do instalador (boas-vindas) capturado",
             os.path.exists(os.path.join(BASE, "logs",
                                         "913-inst-1.png")))
        print("AGUARDANDO logs/click.txt com 'x y' ...",
              flush=True)
        xy = None
        ini = time.time()
        while time.time() - ini < 900:
            if os.path.exists(CLICK):
                with open(CLICK) as f:
                    partes = f.read().split()
                if len(partes) == 2:
                    xy = (int(partes[0]), int(partes[1]))
                    break
            time.sleep(2)
        nota("clique de navegacao recebido", xy is not None)
        if xy:
            g.enviar("DISPLAY=:0 python3 /tmp/clicar.py %d %d"
                     % xy)
            time.sleep(8)
            dump(g, "913-inst-2")
            nota("screendump pos-clique (tela de discos) "
                 "capturado",
                 os.path.exists(os.path.join(BASE, "logs",
                                             "913-inst-2.png")))
            d0 = len(g.texto())
            g.enviar("pgrep -f instalador.propria; echo VIVO=$?; "
                     "cat /tmp/gui.log; echo FIMVIVO")
            g.esperar("\nFIMVIVO", 30, d0)
            seg = g.texto()[d0:]
            print("VIVO-SEG:", seg[-500:].replace("\n", " | "),
                  flush=True)
            nota("processo do instalador VIVO apos navegar",
                 "VIVO=0" in seg)
            nota("sem 'elemento invalido' no log do instalador",
                 "elemento invalido" not in seg)
        with open(os.path.join(BASE, "logs",
                               "transcript-desk.txt"), "w") as f:
            f.write(g.texto())
    finally:
        g.desligar()
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)


if __name__ == "__main__":
    main()
