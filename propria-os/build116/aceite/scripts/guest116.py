#!/usr/bin/env python3
# guest114.py - sobe um guest QEMU (sockets ser/mon/qmp no
# diretorio do aceite) e fica como dono unico das conexoes,
# executando comandos de uma fila (aceite/fila-<nome>.txt) que o
# drv114.py alimenta. Resultados vao para aceite/saida-<nome>.log.
# Uso: guest114.py <nome> <disco1[,disco2]> <senha|-> [wizard]
import glob
import json
import os
import socket
import subprocess
import sys
import threading
import time

BASE = "/home/hatch/workspace/propria-os/build116/aceite"
QEMU = "/home/hatch/workspace/tools/qemu"
NOME = sys.argv[1]
DISCOS = sys.argv[2].split(",")
SENHA = sys.argv[3]
WIZARD = len(sys.argv) > 4 and sys.argv[4] == "wizard"
SER = os.path.join(BASE, "ser-%s.sock" % NOME)
MON = os.path.join(BASE, "mon-%s.sock" % NOME)
QMP = os.path.join(BASE, "qmp-%s.sock" % NOME)
FILA = os.path.join(BASE, "fila-%s.txt" % NOME)
SAIDA = os.path.join(BASE, "saida-%s.log" % NOME)
PRONTO = os.path.join(BASE, "pronto-%s.txt" % NOME)

for p in (SER, MON, QMP, FILA, PRONTO):
    if os.path.exists(p):
        os.unlink(p)

cmd = [QEMU, "-m", "4096", "-display", "none", "-vga", "std",
       "-usb", "-device", "usb-tablet",
       "-serial", "unix:%s,server,nowait" % SER,
       "-monitor", "unix:%s,server,nowait" % MON,
       "-qmp", "unix:%s,server,nowait" % QMP,
       "-no-reboot",
       "-netdev", "user,id=net0,hostfwd=tcp::2226-:22",
       "-device", "e1000,netdev=net0"]
# boot direto pelo kernel quando o 1o disco e a imagem combinada
# (iso9660 no offset 0): usa o cache extraido por xorriso
kc = sorted(glob.glob(os.path.join(BASE, "kernel-cache",
                                   "*-vmlinuz")))
if DISCOS[0].endswith("live912.img") and kc:
    v = kc[0]
    i = v.replace("-vmlinuz", "-initramfs")
    cmd += ["-kernel", v, "-initrd", i, "-append",
            "modules=loop,squashfs,sd-mod,usb-storage quiet"]
for idx, d in enumerate(DISCOS):
    cmd += ["-drive", "file=%s,format=raw,if=ide,index=%d"
            % (d, idx)]
cmd += ["-boot", "order=c"]
errf = open(os.path.join(BASE, "logs", "qemu-%s.err" % NOME),
            "wb")
qemu = subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                        stderr=errf)


def conectar(path, tentativas=200):
    for _ in range(tentativas):
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.connect(path)
            s.settimeout(2)
            return s
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("nao conectou: " + path)


ssock = conectar(SER)
msock = conectar(MON)
buf = []
lock = threading.Lock()
vivo = True


def leitor():
    while vivo:
        try:
            b = ssock.recv(4096)
            if not b:
                break
            with lock:
                buf.append(b.decode("utf-8", "replace"))
        except (socket.timeout, TimeoutError):
            continue
        except OSError:
            break


threading.Thread(target=leitor, daemon=True).start()


def texto():
    with lock:
        return "".join(buf)


def esperar(trecho, timeout, desde=0):
    ini = time.time()
    while time.time() - ini < timeout:
        if trecho in texto()[desde:]:
            return True
        if qemu.poll() is not None:
            return False
        time.sleep(0.5)
    return False


def enviar(s):
    ssock.sendall((s + "\n").encode())


def mon(c, espera=0.4):
    msock.sendall((c + "\n").encode())
    time.sleep(espera)
    try:
        msock.recv(65536)
    except (socket.timeout, TimeoutError):
        pass


_qs = [None]


def qmp_click(x, y):
    if _qs[0] is None:
        q = conectar(QMP)
        q.recv(65536)
        q.sendall(b'{"execute":"qmp_capabilities"}\n')
        q.recv(65536)
        _qs[0] = q
    q = _qs[0]
    mx = int(x * 0x7FFF / 1280)
    my = int(y * 0x7FFF / 800)

    def ev(eventos):
        c = {"execute": "input-send-event",
             "arguments": {"events": eventos}}
        q.sendall((json.dumps(c) + "\n").encode())
        time.sleep(0.3)
        try:
            q.recv(65536)
        except (socket.timeout, TimeoutError):
            pass

    ev([{"type": "abs", "data": {"axis": "x", "value": mx}},
        {"type": "abs", "data": {"axis": "y", "value": my}}])
    time.sleep(0.4)
    ev([{"type": "btn", "data": {"button": "left", "down": True}}])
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


def digitar(t, pausa=0.055):
    for ch in t:
        if ch == "\n":
            mon("sendkey ret", 0.12)
        elif ch.isupper():
            mon("sendkey shift-" + ch.lower(), 0.05)
        elif ch in TECLAS:
            mon("sendkey " + TECLAS[ch], pausa)
        else:
            saida("sem tecla: %r" % ch)


def saida(msg):
    with open(SAIDA, "a") as f:
        f.write(msg + "\n")
    print(msg, flush=True)


def ppm2png(ppm, png):
    subprocess.run(["python3", os.path.join(
        BASE, "scripts", "ppm2png.py"), ppm, png],
        capture_output=True)


def executar(linha):
    partes = linha.split(" ", 1)
    op = partes[0]
    arg = partes[1] if len(partes) > 1 else ""
    if op == "dump":
        ppm = os.path.join(BASE, "provas", arg + ".ppm")
        mon("screendump " + ppm, 1.2)
        ppm2png(ppm, os.path.join(BASE, "provas", arg + ".png"))
        saida("dump feito: " + arg)
    elif op == "click":
        x, y = arg.split()
        qmp_click(int(x), int(y))
        saida("click %s %s" % (x, y))
    elif op == "type":
        digitar(arg)
        saida("digitado: %d chars" % len(arg))
    elif op == "typefile":
        with open(arg) as f:
            digitar(f.read())
        saida("digitado arquivo: " + arg)
    elif op == "key":
        mon("sendkey " + arg, 0.3)
        saida("tecla: " + arg)
    elif op == "serial":
        d0 = len(texto())
        enviar(arg)
        time.sleep(2)
        saida("serial>> " + texto()[d0:][-800:].replace("\n",
                                                        " | "))
    elif op == "serialwait":
        trecho, _, tmo = arg.rpartition(" ")
        d0 = len(texto())
        ok = esperar(trecho, float(tmo), d0)
        saida("serialwait %r -> %s" % (trecho, ok))
    elif op == "sleep":
        time.sleep(float(arg))
        saida("sleep " + arg)
    elif op == "poweroff":
        enviar("poweroff")
        saida("poweroff enviado")
    elif op == "quit":
        saida("encerrando")
        return False
    else:
        saida("op desconhecida: " + op)
    return True


def main():
    if WIZARD:
        if esperar("primeira inicializacao", 1500):
            time.sleep(3)
            enviar(SENHA)
            time.sleep(5)
            enviar(SENHA)
            saida("wizard respondido")
        else:
            saida("wizard NAO apareceu")
    ok = esperar("propria> ", 1500)
    saida("shell propria: %s" % ok)
    with open(PRONTO, "w") as f:
        f.write("pronto\n")
    pos = 0
    while True:
        linhas = []
        if os.path.exists(FILA):
            with open(FILA) as f:
                linhas = f.read().splitlines()
        while pos < len(linhas):
            linha = linhas[pos].strip()
            pos += 1
            if linha:
                if not executar(linha):
                    try:
                        qemu.wait(timeout=30)
                    except Exception:
                        qemu.kill()
                    return
        if qemu.poll() is not None:
            saida("qemu saiu: %s" % qemu.poll())
            return
        time.sleep(1)


main()
