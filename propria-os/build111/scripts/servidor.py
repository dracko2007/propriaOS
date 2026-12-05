#!/usr/bin/env python3
# servidor.py - canal host<->guest da build111 (porta 8898):
# GET serve build111/scripts/passo/<nome>; PUT grava o corpo em
# build111/provas/<nome>. Usado pelos passos rodados no guest
# (via xterm root): o guest busca o script por curl e devolve o
# resultado por curl -T (PUT).
import http.server
import os
import threading

BASE = "/home/hatch/workspace/propria-os/build111"
PASSO = os.path.join(BASE, "scripts", "passo")
PROVAS = os.path.join(BASE, "provas")


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        nome = os.path.basename(self.path)
        p = os.path.join(PASSO, nome)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                corpo = f.read()
            self.send_response(200)
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
        else:
            self.send_response(404)
            self.end_headers()

    def do_PUT(self):
        nome = os.path.basename(self.path)
        n = int(self.headers.get("Content-Length", 0))
        corpo = self.rfile.read(n)
        os.makedirs(PROVAS, exist_ok=True)
        with open(os.path.join(PROVAS, nome), "wb") as f:
            f.write(corpo)
        self.send_response(200)
        self.end_headers()

    # o wget do busybox (o cliente do guest) manda por POST
    do_POST = do_PUT

    def log_message(self, *a):
        pass


def iniciar(porta=8898):
    httpd = http.server.ThreadingHTTPServer(("0.0.0.0", porta), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd
