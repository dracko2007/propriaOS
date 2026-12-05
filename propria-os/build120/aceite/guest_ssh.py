#!/usr/bin/env python3
# guest_ssh.py - roda UM comando no guest a120 via SSH (hostfwd 2222),
# autenticando por senha com pty (sem sshpass/paramiko no rig).
# Uso: guest_ssh.py <usuario> <senha> <comando...>
import os
import pty
import select
import sys
import time

usuario, senha = sys.argv[1], sys.argv[2]
comando = " ".join(sys.argv[3:])

argv = ["ssh", "-p", "2222", "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR",
        "-o", "ConnectTimeout=8", "%s@127.0.0.1" % usuario, comando]

pid, fd = pty.fork()
if pid == 0:
    os.execvp("ssh", argv)

saida = b""
envios = 0
ultimo_envio = 0.0
limite = time.time() + 115
while time.time() < limite:
    r, _, _ = select.select([fd], [], [], 0.5)
    if fd in r:
        try:
            dados = os.read(fd, 65536)
        except OSError:
            break
        if not dados:
            break
        saida += dados
        # responde a cada novo pedido de senha (ssh e, se houver, su)
        if (b"assword" in dados and envios < 3
                and time.time() - ultimo_envio > 1.0):
            os.write(fd, (senha + "\n").encode())
            envios += 1
            ultimo_envio = time.time()
    # processo filho terminou?
    wpid, status = os.waitpid(pid, os.WNOHANG)
    if wpid == pid:
        # drena o restante
        try:
            while True:
                dados = os.read(fd, 65536)
                if not dados:
                    break
                saida += dados
        except OSError:
            pass
        codigo = os.waitstatus_to_exitcode(status)
        sys.stdout.write(saida.decode("utf-8", "replace"))
        sys.exit(codigo)

try:
    os.kill(pid, 9)
except OSError:
    pass
sys.stdout.write(saida.decode("utf-8", "replace"))
sys.exit(124)
