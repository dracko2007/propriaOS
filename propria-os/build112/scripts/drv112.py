#!/usr/bin/env python3
# drv113.py - driver manual do guest "drv": monitor HMP
# (screendump/sendkey), QMP (cliques) e serial (leitura).
# Uso: drv113.py dump <nome> | click <x> <y> | type <texto> |
#      key <nome> | serial [texto]
import json
import os
import socket
import subprocess
import sys
import time

BASE = "/home/hatch/workspace/propria-os/build112"
_NOME = os.environ.get("DRV", "drv")
MON = BASE + "/mon-%s.sock" % _NOME
QMP = BASE + "/qmp-%s.sock" % _NOME
SER = BASE + "/ser-%s.sock" % _NOME


def mon(cmd, espera=0.6):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(MON)
    s.settimeout(3)
    try:
        s.recv(65536)
    except Exception:
        pass
    s.sendall((cmd + "\n").encode())
    time.sleep(espera)
    try:
        s.recv(65536)
    except Exception:
        pass
    s.close()


def dump(nome):
    ppm = "%s/logs/%s.ppm" % (BASE, nome)
    mon("screendump " + ppm, 1.5)
    subprocess.run(["python3",
                    "/home/hatch/workspace/propria-os/build112"
                    "/scripts/ppm2png.py", ppm,
                    "%s/logs/%s.png" % (BASE, nome)],
                   capture_output=True)
    print("dump:", nome)


def click(x, y):
    q = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    q.connect(QMP)
    q.settimeout(3)
    q.recv(65536)
    q.sendall(b'{"execute":"qmp_capabilities"}\n')
    q.recv(65536)

    def ev(eventos):
        cmd = {"execute": "input-send-event",
               "arguments": {"events": eventos}}
        q.sendall((json.dumps(cmd) + "\n").encode())
        time.sleep(0.25)
        try:
            q.recv(65536)
        except Exception:
            pass

    mx = int(x * 0x7FFF / 1280)
    my = int(y * 0x7FFF / 800)
    ev([{"type": "abs", "data": {"axis": "x", "value": mx}},
        {"type": "abs", "data": {"axis": "y", "value": my}}])
    time.sleep(0.3)
    ev([{"type": "btn", "data": {"button": "left", "down": True}}])
    time.sleep(0.3)
    ev([{"type": "btn", "data": {"button": "left", "down": False}}])
    q.close()
    print("click:", x, y)


TECLAS = {}
for c in "abcdefghijklmnopqrstuvwxyz0123456789":
    TECLAS[c] = c
TECLAS.update({
    " ": "spc", "-": "minus", "=": "equal", "/": "slash",
    ".": "dot", ",": "comma", ";": "semicolon", ":": "shift-semicolon",
    "'": "apostrophe", '"': "shift-apostrophe", "\\": "backslash",
    "|": "shift-backslash", "_": "shift-minus", "+": "shift-equal",
    ">": "shift-dot", "<": "shift-comma", "$": "shift-4",
    "%": "shift-5", "(": "shift-9", ")": "shift-0", "*": "shift-8",
    "#": "shift-3", "!": "shift-1", "?": "shift-slash",
    "[": "bracket_left", "]": "bracket_right",
    "{": "shift-bracket_left", "}": "shift-bracket_right",
    "@": "shift-2", "^": "shift-6", "&": "shift-7", "~": "shift-grave",
    "`": "grave",
})


def type_text(texto):
    for ch in texto:
        if ch == "\n":
            mon("sendkey ret", 0.12)
        elif ch.isupper():
            mon("sendkey shift-" + ch.lower(), 0.05)
        elif ch in TECLAS:
            mon("sendkey " + TECLAS[ch], 0.05)
        else:
            print("sem tecla para:", repr(ch))
    print("digitado:", len(texto), "chars")


def serial(texto, espera=3.0):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(SER)
    s.settimeout(2)
    if texto:
        s.sendall((texto + "\n").encode())
    time.sleep(espera)
    out = b""
    try:
        while True:
            b = s.recv(4096)
            if not b:
                break
            out += b
    except Exception:
        pass
    s.close()
    print(out.decode("utf-8", "replace")[-1200:])


def dclick(x, y):
    q = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    q.connect(QMP)
    q.settimeout(3)
    q.recv(65536)
    q.sendall(b'{"execute":"qmp_capabilities"}\n')
    q.recv(65536)

    def ev(eventos, espera=0.12):
        cmd = {"execute": "input-send-event",
               "arguments": {"events": eventos}}
        q.sendall((json.dumps(cmd) + "\n").encode())
        time.sleep(espera)
        try:
            q.recv(65536)
        except Exception:
            pass

    mx = int(x * 0x7FFF / 1280)
    my = int(y * 0x7FFF / 800)
    ev([{"type": "abs", "data": {"axis": "x", "value": mx}},
        {"type": "abs", "data": {"axis": "y", "value": my}}], 0.3)
    for _ in range(2):
        ev([{"type": "btn", "data": {"button": "left",
                                     "down": True}}])
        ev([{"type": "btn", "data": {"button": "left",
                                     "down": False}}])
    q.close()
    print("dclick:", x, y)


if __name__ == "__main__":
    op = sys.argv[1]
    if op == "dump":
        dump(sys.argv[2])
    elif op == "click":
        click(int(sys.argv[2]), int(sys.argv[3]))
    elif op == "dclick":
        dclick(int(sys.argv[2]), int(sys.argv[3]))
    elif op == "type":
        type_text(sys.argv[2])
    elif op == "typefile":
        with open(sys.argv[2]) as f:
            type_text(f.read())
    elif op == "key":
        mon("sendkey " + sys.argv[2], 0.3)
    elif op == "serial":
        serial(sys.argv[2] if len(sys.argv) > 2 else "",
               float(sys.argv[3]) if len(sys.argv) > 3 else 3.0)
