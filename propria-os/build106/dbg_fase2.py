#!/usr/bin/env python3
# Fase 2 da depuracao: conecta no guest vivo (sockets dbg) e
# interroga o estado da ponte de atualizacao.
import os
import socket
import sys
import threading
import time

sys.path.insert(0, "/home/hatch/workspace/propria-os/build104")
sys.path.insert(0, "/home/hatch/workspace/propria-os/build106")
sys.argv = [sys.argv[0], "/dev/null"]
from testar_instalador93 import ppm2png

B104 = "/home/hatch/workspace/propria-os/build104"
BASE = "/home/hatch/workspace/propria-os/build106"


class Lig:
    def __init__(self):
        self.ser = os.path.join(B104, "ser-dbg.sock")
        self.mon = os.path.join(B104, "mon-dbg.sock")
        self.sock = socket.socket(socket.AF_UNIX,
                                  socket.SOCK_STREAM)
        self.sock.connect(self.ser)
        self.sock.settimeout(2)
        self.msock = socket.socket(socket.AF_UNIX,
                                   socket.SOCK_STREAM)
        self.msock.connect(self.mon)
        self.msock.settimeout(2)
        self.buf = []
        self.lock = threading.Lock()
        self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()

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
            time.sleep(0.5)
        return False

    def enviar(self, s):
        self.sock.sendall((s + "\n").encode())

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


def serial(g, cmd, marca, timeout=90):
    d0 = len(g.texto())
    g.enviar(cmd + "; echo " + marca)
    g.esperar(marca, timeout, d0)
    seg = g.texto()[d0:]
    print("### %s\n%s" % (cmd, seg[-1800:]), flush=True)
    return seg


def main():
    import functools
    import http.server
    handler = functools.partial(http.server.SimpleHTTPRequestHandler,
                                directory=BASE)
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", 8898),
                                            handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    g = Lig()
    time.sleep(2)
    serial(g, "cat /opt/propria/dados/.sistema/"
              "atualizacao-disponivel.txt", "EST1", 60)
    serial(g, "tail -5 /opt/propria/dados/.sistema/"
              "verificacao.log", "VER1", 60)
    serial(g, "tail -20 /var/log/desktop.log", "DESK1", 60)
    serial(g, "wget -q -O /tmp/janelas.py "
              "http://10.0.2.2:8898/janelas.py; "
              "DISPLAY=:0 python3 /tmp/janelas.py", "JAN1", 90)
    ppm = os.path.join(BASE, "logs", "dbg-2.ppm")
    g.screendump(ppm)
    ppm2png(ppm, os.path.join(BASE, "logs", "dbg-2.png"))
    print("DUMP dbg-2", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
