#!/usr/bin/env python3
# drv123.py - driver QMP da build123 (roda NO rig). Uso:
#   drv123.py shot <nome> <saida.png>
#   drv123.py click <nome> <x> <y>
#   drv123.py key <nome> <qmp-key> [mais...]     ex.: ret, esc, f1, a, spc
#   drv123.py type <nome> <texto>                (digita via sendkey)
#   drv123.py status <nome>
import json, socket, sys, time, os

BASE = os.path.expanduser("~/propria-aceite/run")

def qmp(nome, cmds):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(os.path.join(BASE, nome + "-qmp.sock"))
    f = s.makefile("rw", encoding="utf-8", newline="\r\n")
    f.readline()  # greeting
    f.write(json.dumps({"execute": "qmp_capabilities"}) + "\r\n"); f.flush(); f.readline()
    out = []
    for c in cmds:
        f.write(json.dumps(c) + "\r\n"); f.flush()
        out.append(f.readline())
    s.close()
    return out

def shot(nome, saida):
    qmp(nome, [{"execute": "screendump", "arguments": {"filename": saida, "format": "png"}}])
    time.sleep(0.4)
    print("shot:", saida)

KEYMAP = {c: c for c in "abcdefghijklmnopqrstuvwxyz0123456789"}
KEYMAP.update({" ": "spc", "-": "minus", ".": "dot", ",": "comma", "/": "slash",
               "_": "shift-minus", ":": "shift-semicolon", ";": "semicolon",
               "'": "apostrophe", '"': "shift-apostrophe", "!": "shift-1",
               "@": "shift-2", "#": "shift-3", "$": "shift-4", "%": "shift-5",
               "(": "shift-9", ")": "shift-0", "=": "equal", "+": "shift-equal",
               "?": "shift-slash", "<": "shift-comma", ">": "shift-dot",
               "[": "bracket_left", "]": "bracket_right", "*": "shift-8",
               "&": "shift-7", "^": "shift-6", "~": "shift-grave_accent",
               "`": "grave_accent", "\\": "backslash", "|": "shift-backslash",
               "{": "shift-bracket_left", "}": "shift-bracket_right"})

def sendkey(nome, combo):
    keys = [{"type": "qcode", "data": k} for k in combo.split("-")] if not combo.startswith("shift-") or combo.count("-") > 1 else None
    # combos simples tipo "shift-a": split trata cada parte como tecla
    parts = combo.split("-")
    keys = [{"type": "qcode", "data": p} for p in parts]
    qmp(nome, [{"execute": "send-key", "arguments": {"keys": keys}}])
    time.sleep(0.05)

def click(nome, x, y):
    # usb-tablet: eventos absolutos via input-send-event (eixos abs-x/abs-y em 0..32767 para 1366x768? o padrao dos drivers antigos: usa-se btn left com abs)
    evs = [
        {"execute": "input-send-event", "arguments": {"events": [
            {"type": "abs", "data": {"axis": "abs-x", "value": int(x * 32767 / 1366)}},
            {"type": "abs", "data": {"axis": "abs-y", "value": int(y * 32767 / 768)}}]}},
        {"execute": "input-send-event", "arguments": {"events": [
            {"type": "btn", "data": {"button": "left", "down": True}}]}},
        {"execute": "input-send-event", "arguments": {"events": [
            {"type": "btn", "data": {"button": "left", "down": False}}]}},
    ]
    qmp(nome, evs)
    time.sleep(0.3)
    print("click:", x, y)

def digitar(nome, texto):
    for ch in texto:
        if ch == "\n":
            sendkey(nome, "ret"); continue
        if ch.isupper():
            sendkey(nome, "shift-" + ch.lower()); continue
        k = KEYMAP.get(ch)
        if k is None:
            print("sem mapa para:", repr(ch)); continue
        if k.startswith("shift-"):
            sendkey(nome, k)
        else:
            sendkey(nome, k)
    print("digitado:", texto[:40])

if __name__ == "__main__":
    cmd, nome = sys.argv[1], sys.argv[2]
    if cmd == "shot": shot(nome, sys.argv[3])
    elif cmd == "click": click(nome, int(sys.argv[3]), int(sys.argv[4]))
    elif cmd == "key":
        for k in sys.argv[3:]: sendkey(nome, k)
        print("keys ok")
    elif cmd == "type": digitar(nome, sys.argv[3])
    elif cmd == "status":
        print(qmp(nome, [{"execute": "query-status"}]))
