#!/usr/bin/env python3
# Sonda interativa: conecta no serial de um guest ja rodando
# (socket ser-<nome>.sock do aceite) e executa passos
# "espera_segundos|texto-a-enviar" lidos de argv, imprimindo a
# cauda do serial apos cada passo. Sem texto = so espera/le.
import socket
import sys
import threading
import time

nome = sys.argv[1]
passos = sys.argv[2:]
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.connect("/home/hatch/workspace/propria-os/build114/aceite/"
          "ser-%s.sock" % nome)
s.settimeout(2)
buf = []
lock = threading.Lock()
vivo = True


def leitor():
    while vivo:
        try:
            b = s.recv(4096)
            if not b:
                break
            with lock:
                buf.append(b.decode("utf-8", "replace"))
        except (socket.timeout, TimeoutError):
            continue
        except OSError:
            break


threading.Thread(target=leitor, daemon=True).start()
time.sleep(1)
for p in passos:
    espera, _, texto = p.partition("|")
    time.sleep(float(espera))
    if texto:
        s.sendall((texto + "\n").encode())
        time.sleep(1)
    with lock:
        t = "".join(buf)
    print("=== passo %r | cauda:\n%s" % (p, t[-1200:]), flush=True)
vivo = False
