#!/usr/bin/env python3
# drv117.py - driver QMP do aceite da build117 (rig KVM do dono).
# Como o qmp.py do rig, mas com arrasto (drag) e digitacao de texto,
# que as provas de janela (mover/redimensionar) e o instalador pedem.
#
# Uso: drv117.py <nome> <op> [args]
#   shot <arq.png>            screendump PNG
#   click <x> <y>             clique esquerdo (coords da tela)
#   dclick <x> <y>            clique duplo
#   drag <x1> <y1> <x2> <y2>  arrasto com o botao esquerdo
#   type <texto>              digita o texto (send-key por tecla)
#   key <combo>               ex.: ret, esc, ctrl-alt-f1, shift-tab
#   sleep <s>                 espera
#   status                    query-status
# Resolucao p/ o ponteiro absoluto: RES=1366x768 (padrao).
import json
import os
import socket
import sys
import time

BASE = os.path.join(os.path.expanduser("~"), "propria-aceite")
NOME = sys.argv[1]
SOCK = os.path.join(BASE, "run", "%s-qmp.sock" % NOME)
RES = os.environ.get("RES", "1366x768")
LARG, ALT = (int(v) for v in RES.split("x"))


def conectar(tentativas=50):
    for _ in range(tentativas):
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.connect(SOCK)
            s.settimeout(10)
            return s
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("nao conectou: " + SOCK)


class QMP:
    def __init__(self):
        self.s = conectar()
        self._ler()
        self.cmd("qmp_capabilities")

    def _ler(self):
        buf = b""
        while not buf.endswith(b"\n"):
            b = self.s.recv(65536)
            if not b:
                break
            buf += b
        return json.loads(buf.decode("utf-8", "replace"))

    def cmd(self, execute, arguments=None):
        c = {"execute": execute}
        if arguments:
            c["arguments"] = arguments
        self.s.sendall((json.dumps(c) + "\n").encode())
        while True:
            r = self._ler()
            if "return" in r or "error" in r:
                return r

    def eventos(self, evs):
        r = self.cmd("input-send-event", {"events": evs})
        if "error" in r:
            print("QMP erro:", r["error"], file=sys.stderr)
        time.sleep(0.25)
        return r

    def mover(self, x, y):
        # formato "abs" classico - o que o harness provado das
        # builds 111-116 usa (o formato abs_x/abs_y nao moveu o
        # ponteiro neste QEMU 10 do rig).
        self.eventos([
            {"type": "abs", "data": {"axis": "x",
             "value": int(x * 0x7FFF / LARG)}},
            {"type": "abs", "data": {"axis": "y",
             "value": int(y * 0x7FFF / ALT)}},
        ])

    def botao(self, desce):
        self.eventos([{"type": "btn",
                       "data": {"button": "left", "down": desce}}])

    def click(self, x, y, duplo=False):
        self.mover(x, y)
        time.sleep(0.2)
        for _ in range(2 if duplo else 1):
            self.botao(True)
            time.sleep(0.15)
            self.botao(False)
            time.sleep(0.25)

    def drag(self, x1, y1, x2, y2, passos=14):
        self.mover(x1, y1)
        time.sleep(0.15)
        self.botao(True)
        time.sleep(0.15)
        for i in range(1, passos + 1):
            self.mover(x1 + (x2 - x1) * i // passos,
                       y1 + (y2 - y1) * i // passos)
            time.sleep(0.05)
        time.sleep(0.15)
        self.botao(False)
        time.sleep(0.2)

    def tecla(self, qcodes):
        keys = [{"type": "qcode", "data": q} for q in qcodes]
        self.cmd("send-key", {"keys": keys})


MAPA = {}
for c in "abcdefghijklmnopqrstuvwxyz0123456789":
    MAPA[c] = [c]
MAPA.update({
    " ": ["spc"], ".": ["dot"], ",": ["comma"], "-": ["minus"],
    "/": ["slash"], "\\": ["backslash"], ";": ["semicolon"],
    ":": ["shift", "semicolon"], "=": ["equal"], "'": ["apostrophe"],
    "[": ["bracket_left"], "]": ["bracket_right"], "`": ["grave_accent"],
    "\n": ["ret"], "\t": ["tab"],
})
for c, base in list(MAPA.items()):
    pass
for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    MAPA[c] = ["shift", c.lower()]
MAPA.update({
    "!": ["shift", "1"], "@": ["shift", "2"], "#": ["shift", "3"],
    "$": ["shift", "4"], "%": ["shift", "5"], "^": ["shift", "6"],
    "&": ["shift", "7"], "*": ["shift", "8"], "(": ["shift", "9"],
    ")": ["shift", "0"], "_": ["shift", "minus"], "+": ["shift", "equal"],
    "?": ["shift", "slash"], "<": ["shift", "comma"],
    ">": ["shift", "dot"], "|": ["shift", "backslash"],
    '"': ["shift", "apostrophe"], "~": ["shift", "grave_accent"],
    "{": ["shift", "bracket_left"], "}": ["shift", "bracket_right"],
})


def main():
    q = QMP()
    op = sys.argv[2]
    a = sys.argv[3:]
    if op == "shot":
        print(q.cmd("screendump", {"filename": a[0], "format": "png"}))
    elif op == "click":
        q.click(int(a[0]), int(a[1]))
    elif op == "dclick":
        q.click(int(a[0]), int(a[1]), duplo=True)
    elif op == "drag":
        q.drag(int(a[0]), int(a[1]), int(a[2]), int(a[3]))
    elif op == "type":
        for ch in a[0]:
            q.tecla(MAPA[ch])
            time.sleep(0.03)
    elif op == "key":
        q.tecla(a[0].split("-"))
    elif op == "sleep":
        time.sleep(float(a[0]))
    elif op == "status":
        print(q.cmd("query-status"))
    else:
        print("op desconhecida:", op)
        sys.exit(2)


if __name__ == "__main__":
    main()
