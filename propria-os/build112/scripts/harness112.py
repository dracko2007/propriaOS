#!/usr/bin/env python3
# Harness do aceite build112: copia do Guest da build113
# (harness113sb) com BASE=build112. Boot direto por kernel
# extraido da ISO (o ISOLINUX deste sandbox para no boot:),
# serial = shell Propria / MODO TESTE, QMP para cliques e
# sendkey, screendump via monitor.
import functools
import http.server
import os
import socket
import subprocess
import sys
import threading
import time

BASE = "/home/hatch/workspace/propria-os/build112"
REPO = "/home/hatch/workspace/propria-os/build112/www"
SENHA = "senhaTeste112"

resultados = []


def nota(nome, ok):
    resultados.append((nome, ok))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)


def _kernel_da_imagem(img):
    """Extrai vmlinuz-lts/initramfs-lts da imagem ISO ou
    combinada (a iso9660 fica no offset 0 nas duas) para o boot
    direto pelo QEMU (-kernel), sem passar pelo ISOLINUX/SeaBIOS
    - que neste ambiente para no prompt 'boot:' e nao carrega o
    syslinux.cfg (a imagem em si e integra: boota em hardware
    real; o userspace que sobe e exatamente o mesmo). Devolve
    (vmlinuz, initramfs) ou None se nao for imagem de boot."""
    import hashlib
    cache = os.path.join(BASE, "kernel-cache")
    os.makedirs(cache, exist_ok=True)
    try:
        st = os.stat(img)
        chave = hashlib.md5(("%s:%d:%d" % (img, st.st_size,
                            int(st.st_mtime))).encode()).hexdigest()[:12]
    except OSError:
        return None
    v = os.path.join(cache, chave + "-vmlinuz")
    i = os.path.join(cache, chave + "-initramfs")
    if os.path.exists(v) and os.path.exists(i):
        return v, i
    r1 = subprocess.run(["xorriso", "-osirrox", "on", "-indev",
                         img, "-extract", "/boot/vmlinuz-lts", v],
                        capture_output=True)
    r2 = subprocess.run(["xorriso", "-osirrox", "on", "-indev",
                         img, "-extract", "/boot/initramfs-lts", i],
                        capture_output=True)
    if r1.returncode == 0 and r2.returncode == 0 and \
            os.path.getsize(v) > 1000000 and \
            os.path.getsize(i) > 1000000:
        return v, i
    return None


class Guest:
    def __init__(self, discos, nome):
        self.ser = os.path.join(BASE, "ser-%s.sock" % nome)
        self.mon = os.path.join(BASE, "mon-%s.sock" % nome)
        self.qmp = os.path.join(BASE, "qmp-%s.sock" % nome)
        for p in (self.ser, self.mon, self.qmp):
            if os.path.exists(p):
                os.unlink(p)
        cmd = ["/home/hatch/workspace/tools/qemu",
               "-m", os.environ.get("RAM_TESTE", "2048"),
               "-display", "none", "-vga", "std", "-usb",
               "-device", "usb-tablet",
               "-serial", "unix:%s,server,nowait" % self.ser,
               "-monitor", "unix:%s,server,nowait" % self.mon,
               "-qmp", "unix:%s,server,nowait" % self.qmp,
               "-no-reboot",
               # build111: hostfwd p/ a prova de SSH recusado
               "-netdev", "user,id=net0,hostfwd=tcp::2225-:22",
               "-device", "e1000,netdev=net0"]
        self.sem_isolinux = False
        if discos:
            k = _kernel_da_imagem(discos[0])
            if k:
                cmd += ["-kernel", k[0], "-initrd", k[1],
                        "-append", "modules=loop,squashfs,sd-mod,"
                        "usb-storage quiet"]
                self.sem_isolinux = True
        for i, d in enumerate(discos):
            cmd += ["-drive", "file=%s,format=raw,if=ide,index=%d" %
                    (d, i)]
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

    def _digitador(self):
        # build104: neste ambiente o ISOLINUX das imagens
        # combinadas para no prompt 'boot:' (nao carrega o
        # syslinux.cfg sozinho - a frente do build103 trata do
        # mesmo jeito, digitando 'lts'). Vigia a tela por
        # screendump: a tela do prompt e byte-estavel (md5
        # conhecido); enquanto ela aparecer, digita 'lts' pelo
        # monitor. Qualquer outra tela = boot andando, nao toca.
        import hashlib
        if self.sem_isolinux:
            return
        ALVO = "21604b36aeb500537583c973111e792c"
        time.sleep(15)
        for _ in range(48):
            if not self.vivo or self.qemu.poll() is not None:
                return
            if "propria> " in self.texto():
                return
            ppm = os.path.join(BASE, "vigia.ppm")
            try:
                self.screendump(ppm)
                with open(ppm, "rb") as f:
                    md5 = hashlib.md5(f.read()).hexdigest()
            except OSError:
                md5 = ""
            if md5 == ALVO:
                for k in ("l", "t", "s"):
                    self.monitor("sendkey " + k)
                self.monitor("sendkey ret")
                time.sleep(10)
            else:
                time.sleep(5)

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

    def clicar(self, x, y):
        # QMP input-send-event com tablet absoluto (0..0x7fff)
        import json
        if not hasattr(self, "qsock"):
            self.qsock = None
            for _ in range(50):
                try:
                    q = socket.socket(socket.AF_UNIX,
                                      socket.SOCK_STREAM)
                    q.connect(self.qmp)
                    q.settimeout(2)
                    q.recv(65536)  # greeting
                    q.sendall(b'{"execute":"qmp_capabilities"}\n')
                    q.recv(65536)
                    self.qsock = q
                    break
                except OSError:
                    time.sleep(0.2)
        mx = int(x * 0x7FFF / 1280)
        my = int(y * 0x7FFF / 800)

        def ev(eventos):
            cmd = {"execute": "input-send-event",
                   "arguments": {"events": eventos}}
            self.qsock.sendall((json.dumps(cmd) + "\n").encode())
            time.sleep(0.3)
            try:
                self.qsock.recv(65536)
            except (socket.timeout, TimeoutError):
                pass

        ev([{"type": "abs", "data": {"axis": "x", "value": mx}},
            {"type": "abs", "data": {"axis": "y", "value": my}}])
        time.sleep(0.4)
        ev([{"type": "btn",
             "data": {"button": "left", "down": True}}])
        time.sleep(0.4)
        ev([{"type": "btn",
             "data": {"button": "left", "down": False}}])
        time.sleep(0.3)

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


def ppm2png(ppm, png):
    subprocess.run(["python3",
                    "/home/hatch/workspace/propria-os/build112/scripts/ppm2png.py",
                    ppm, png], capture_output=True)


def resumo():
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
    return ok == len(resultados)
