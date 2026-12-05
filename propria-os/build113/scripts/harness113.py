#!/usr/bin/env python3
# Harness da build113: QEMU com OVMF (UEFI de verdade, pflash -
# o NVRAM persiste num arquivo VARS por cenario), serial,
# monitor HMP, QMP (cliques) e screendump. Uma VM por vez.
import json
import os
import socket
import subprocess
import threading
import time

BASE = "/home/hatch/workspace/propria-os/build113"
QEMU = "/home/hatch/workspace/tools/root/usr/bin/qemu-system-x86_64"
OVMF_CODE = "/usr/share/OVMF/OVMF_CODE_4M.fd"

resultados = []


def nota(nome, ok):
    resultados.append((nome, ok))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)


def ppm2png(ppm, png):
    subprocess.run(["python3",
                    "/home/hatch/workspace/propria-os/build111"
                    "/scripts/ppm2png.py", ppm, png],
                   capture_output=True)


class Guest:
    # discos: lista de imagens raw (ide 0..n). cdrom: imagem
    # opcional. vars_fd: caminho do VARS OVMF (persistente entre
    # boots do mesmo cenario); None = SeaBIOS. boot: "d" (cd),
    # "c" (disco), "menu=on" etc.
    def __init__(self, discos, nome, cdrom=None, vars_fd=None,
                 boot="c", ram="4096", usb_stick=None):
        self.nome = nome
        self.ser = os.path.join(BASE, "ser-%s.sock" % nome)
        self.mon = os.path.join(BASE, "mon-%s.sock" % nome)
        self.qmp = os.path.join(BASE, "qmp-%s.sock" % nome)
        for p in (self.ser, self.mon, self.qmp):
            if os.path.exists(p):
                os.unlink(p)
        cmd = [QEMU, "-m", ram,
               "-display", "none", "-vga", "std", "-usb",
               "-device", "usb-tablet",
               "-serial", "unix:%s,server,nowait" % self.ser,
               "-monitor", "unix:%s,server,nowait" % self.mon,
               "-qmp", "unix:%s,server,nowait" % self.qmp,
               "-no-reboot",
               "-netdev", "user,id=net0,hostfwd=tcp::2224-:22",
               "-device", "e1000,netdev=net0"]
        if vars_fd:
            cmd += ["-drive", "if=pflash,format=raw,readonly=on,"
                    "file=%s" % OVMF_CODE,
                    "-drive", "if=pflash,format=raw,file=%s" %
                    vars_fd]
        for i, d in enumerate(discos):
            cmd += ["-drive", "file=%s,format=raw,if=ide,"
                    "index=%d" % (d, i)]
        if cdrom:
            cmd += ["-drive", "file=%s,format=raw,if=ide,"
                    "index=2,media=cdrom" % cdrom]
        if usb_stick:
            cmd += ["-drive", "id=stick,format=raw,if=none,"
                    "file=%s" % usb_stick,
                    "-device", "usb-storage,drive=stick,"
                    "removable=on"]
        cmd += ["-boot", boot]
        self._errf = open(os.path.join(BASE, "logs",
                                       "qemu-%s.err" % nome), "wb")
        self.qemu = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                                     stderr=self._errf)
        self.sock = None
        for _ in range(150):
            try:
                s = socket.socket(socket.AF_UNIX,
                                  socket.SOCK_STREAM)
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
        for _ in range(150):
            try:
                m = socket.socket(socket.AF_UNIX,
                                  socket.SOCK_STREAM)
                m.connect(self.mon)
                m.settimeout(2)
                self.msock = m
                break
            except OSError:
                time.sleep(0.2)
        self.qsock = None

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

    def dump(self, nome):
        ppm = os.path.join(BASE, "logs", nome + ".ppm")
        self.screendump(ppm)
        png = os.path.join(BASE, "logs", nome + ".png")
        ppm2png(ppm, png)
        return png

    def _qmp(self):
        if self.qsock:
            return self.qsock
        for _ in range(50):
            try:
                q = socket.socket(socket.AF_UNIX,
                                  socket.SOCK_STREAM)
                q.connect(self.qmp)
                q.settimeout(2)
                q.recv(65536)
                q.sendall(b'{"execute":"qmp_capabilities"}\n')
                q.recv(65536)
                self.qsock = q
                return q
            except OSError:
                time.sleep(0.2)
        raise RuntimeError("qmp nao conectou")

    def clicar(self, x, y, tela=(1280, 800)):
        q = self._qmp()
        mx = int(x * 0x7FFF / tela[0])
        my = int(y * 0x7FFF / tela[1])

        def ev(eventos):
            cmd = {"execute": "input-send-event",
                   "arguments": {"events": eventos}}
            q.sendall((json.dumps(cmd) + "\n").encode())
            time.sleep(0.3)
            try:
                q.recv(65536)
            except (socket.timeout, TimeoutError):
                pass

        ev([{"type": "abs", "data": {"axis": "x", "value": mx}},
            {"type": "abs", "data": {"axis": "y", "value": my}}])
        time.sleep(0.4)
        ev([{"type": "btn", "data": {"button": "left",
                                     "down": True}}])
        time.sleep(0.4)
        ev([{"type": "btn", "data": {"button": "left",
                                     "down": False}}])
        time.sleep(0.3)

    TECLAS = {}
    for _c in "abcdefghijklmnopqrstuvwxyz0123456789":
        TECLAS[_c] = _c
    TECLAS.update({
        " ": "spc", "-": "minus", "=": "equal", "/": "slash",
        ".": "dot", ",": "comma", ";": "semicolon",
        ":": "shift-semicolon", "'": "apostrophe",
        '"': "shift-apostrophe", "\\": "backslash",
        "|": "shift-backslash", "_": "shift-minus",
        "+": "shift-equal", ">": "shift-dot", "<": "shift-comma",
        "$": "shift-4", "%": "shift-5", "(": "shift-9",
        ")": "shift-0", "*": "shift-8", "#": "shift-3",
        "!": "shift-1", "?": "shift-slash",
        "[": "bracket_left", "]": "bracket_right",
        "{": "shift-bracket_left", "}": "shift-bracket_right",
        "@": "shift-2", "^": "shift-6", "&": "shift-7",
        "~": "shift-grave", "`": "grave",
    })

    def digitar(self, texto, pausa=0.06):
        for ch in texto:
            if ch == "\n":
                self.monitor("sendkey ret")
            elif ch.isupper():
                self.monitor("sendkey shift-" + ch.lower())
            elif ch in self.TECLAS:
                self.monitor("sendkey " + self.TECLAS[ch])
            else:
                print("sem tecla:", repr(ch), flush=True)
            time.sleep(pausa)

    def tecla(self, nome):
        self.monitor("sendkey " + nome)

    def reset(self):
        self.monitor("system_reset")

    def desligar(self):
        try:
            self.enviar("poweroff")
        except OSError:
            pass
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 60:
            time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None:
            self.qemu.kill()


def resumo():
    ok = sum(1 for _, r in resultados if r)
    print("RESULTADO: %d/%d" % (ok, len(resultados)), flush=True)
    for n, r in resultados:
        print(("OK  " if r else "FALHOU  ") + n, flush=True)
    return ok == len(resultados)
