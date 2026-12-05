#!/usr/bin/env python3
# servidores.py - sobe os dois servidores do aceite e fica:
# 8898 = canal de passos (servidor.py); 8899 = repo OTA.
import functools
import http.server
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import servidor

servidor.iniciar(8898)
h = http.server.ThreadingHTTPServer(
    ("0.0.0.0", 8899),
    functools.partial(http.server.SimpleHTTPRequestHandler,
                      directory="/home/hatch/workspace/propria-os/"
                                "build100/repo"))
threading.Thread(target=h.serve_forever, daemon=True).start()
print("servidores no ar: 8898 (passos) + 8899 (repo)", flush=True)
while True:
    time.sleep(60)
