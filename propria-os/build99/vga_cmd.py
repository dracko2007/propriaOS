#!/usr/bin/env python3
# Dirige o console VGA do Server pelo monitor QEMU (sendkey) e
# fotografa o resultado. Uso: vga_cmd.py "<comando>" <espera_s>
# Mapeia caracteres para codigos sendkey do QEMU.
import socket, subprocess, sys, time

MON = "/home/hatch/workspace/propria-os/build99/mon-server3.sock"
BASE = "/home/hatch/workspace/propria-os/build99"

KEYS = {}
for c in "abcdefghijklmnopqrstuvwxyz":
    KEYS[c] = c
for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
    KEYS[c] = "shift-" + c.lower()
for c in "0123456789":
    KEYS[c] = c
KEYS.update({
    " ": "spc", "\n": "ret", "-": "minus", "=": "equal", "/": "slash",
    ".": "dot", ",": "comma", ";": "semicolon", ":": "shift-semicolon",
    "'": "apostrophe", '"': "shift-apostrophe", "_": "shift-minus",
    "+": "shift-equal", "|": "shift-backslash", "\\": "backslash",
    "[": "bracket_left", "]": "bracket_right",
    "{": "shift-bracket_left", "}": "shift-bracket_right",
    "(": "shift-9", ")": "shift-0", "*": "shift-8", "#": "shift-3",
    "$": "shift-4", "%": "shift-5", "!": "shift-1", "?": "shift-slash",
    "<": "shift-comma", ">": "shift-dot", "@": "shift-2", "^": "shift-6",
    "&": "shift-7", "~": "shift-grave_accent", "`": "grave_accent",
})

class Mon:
    def __init__(self):
        self.m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.m.connect(MON); self.m.settimeout(5); self.m.recv(4096)
    def cmd(self, c):
        self.m.sendall((c + "\n").encode()); time.sleep(0.15)
        try: self.m.recv(4096)
        except socket.timeout: pass
    def type(self, s):
        for ch in s:
            k = KEYS.get(ch)
            if k: self.cmd("sendkey " + k)
            time.sleep(0.03)
    def shot(self, nome):
        self.cmd("screendump %s/%s.ppm" % (BASE, nome))
        time.sleep(1.5)
        subprocess.run(["python3", "/home/hatch/workspace/propria-os/build89/ppm2png.py",
                        "%s/%s.ppm" % (BASE, nome), "%s/%s.png" % (BASE, nome)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if __name__ == "__main__":
    mon = Mon()
    mon.cmd("sendkey ctrl-alt-f1")
    time.sleep(2)
    mon.shot("vga-tty1")
    if len(sys.argv) > 1 and sys.argv[1]:
        mon.type(sys.argv[1] + "\n")
        time.sleep(float(sys.argv[2]) if len(sys.argv) > 2 else 5)
        mon.shot("vga-cmd")
    print("ok")
