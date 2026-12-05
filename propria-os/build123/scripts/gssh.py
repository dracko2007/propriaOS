#!/usr/bin/env python3
# gssh.py - roda UM comando no guest via ssh com senha (pty stdlib).
# Uso: gssh.py <porta> <usuario> <senha> <comando...>
import os, pty, select, sys, time

porta, user, senha = sys.argv[1], sys.argv[2], sys.argv[3]
comando = " ".join(sys.argv[4:])
argv = ["ssh", "-p", porta, "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=10",
        "-o", "LogLevel=ERROR", "%s@127.0.0.1" % user, comando]
pid, fd = pty.fork()
if pid == 0:
    os.execvp("ssh", argv)
saida = b""
enviou = False
fim = time.time() + 120
while time.time() < fim:
    r, _, _ = select.select([fd], [], [], 1.0)
    if fd in r:
        try:
            dados = os.read(fd, 65536)
        except OSError:
            break
        if not dados:
            break
        saida += dados
        if (b"assword" in saida[-200:]) and not enviou:
            os.write(fd, (senha + "\n").encode())
            enviou = True
    pid2, status = os.waitpid(pid, os.WNOHANG)
    if pid2 == pid:
        # drena o resto
        try:
            while True:
                dados = os.read(fd, 65536)
                if not dados: break
                saida += dados
        except OSError:
            pass
        texto = saida.decode("utf-8", "replace")
        linhas = [l for l in texto.splitlines() if "assword" not in l]
        print("\n".join(linhas))
        sys.exit(os.waitstatus_to_exitcode(status) if hasattr(os, "waitstatus_to_exitcode") else 0)
print(saida.decode("utf-8", "replace"))
print("TIMEOUT gssh", file=sys.stderr)
sys.exit(124)
