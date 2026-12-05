#!/usr/bin/env python3
# fds109.py - prova do ITEM 3 (descritores da fase 2 do
# udhcpc). Reproduz o leitor do motor C (executar_cmd:
# pipe + read ate EOF) com subprocess stdout=PIPE:
#   - chama o caminho de conexao do rede.sh REAL (build109)
#     no chroot com stubs, onde o stub da fase 2 (-b) fica
#     RESIDENTE (sleep 300) sem escrever nada;
#   - o leitor TEM de receber EOF logo que a fase 1 termina
#     e o rede.sh sai, MESMO com a fase 2 viva (se o
#     residente herdasse o stdout, o pipe nunca fecharia);
#   - o residente tem de continuar vivo depois (a fase 1
#     roda sob 'timeout 45': o residente nao pode ser morto
#     por ele) e com os fd 0/1/2 apontando para /dev/null.
import os, select, signal, subprocess, sys, time

H = "/tmp/h109"
P = "/home/hatch/workspace/propria-os/build109/provas"
REDE = "/home/hatch/workspace/propria-os/build109/comp-shell/opt/propria/sistema/rede.sh"
Linhas = []

def diga(s):
    Linhas.append(s)
    print(s, flush=True)

os.makedirs(H, exist_ok=True)
with open(H + "/entrada.txt", "w") as f:
    f.write("ssid=RedeFDS\nsenha=senha-valida-109\n")
for nome in ("residente.pid", "udhcpc.log", "timeout.log"):
    try:
        os.unlink(H + "/" + nome)
    except OSError:
        pass

env = dict(os.environ, REDE109=REDE, STUBS109="stubs-fds",
           MODO109="fds")
proc = subprocess.Popen(["unshare", "-rm", "sh", P + "/dentro.sh"],
                        stdout=subprocess.PIPE, env=env)
t0 = time.time()
dados = b""
eof = False
fd = proc.stdout.fileno()
while time.time() - t0 < 30:
    r, _, _ = select.select([fd], [], [], 0.5)
    if r:
        pedaco = os.read(fd, 4096)
        if pedaco:
            dados += pedaco
        else:
            eof = True
            break
    elif proc.poll() is not None:
        pedaco = os.read(fd, 4096)
        if pedaco:
            dados += pedaco
        else:
            eof = True
            break
dur = time.time() - t0
proc.wait(timeout=10)

diga("saida lida pelo pipe: %r" % dados.decode(errors="replace").strip())
diga("EOF recebido: %s (em %.1f s)" % ("sim" if eof else "NAO", dur))
diga("OK(item3): EOF chegou com a fase 2 viva" if eof and dur < 25
     else "FALHA(item3): sem EOF em tempo util - pipe segurado")

pid = None
try:
    pid = int(open(H + "/residente.pid").read().strip())
except Exception as e:
    diga("FALHA(item3): sem residente.pid (%r)" % e)

if pid:
    try:
        os.kill(pid, 0)
        diga("OK(item3): residente (pid %d) CONTINUA VIVO apos o EOF "
             "- nao foi morto pelo timeout da fase 1" % pid)
    except OSError:
        diga("FALHA(item3): residente (pid %d) morreu" % pid)
        pid = None
if pid:
    fds = {}
    for i in (0, 1, 2):
        try:
            fds[i] = os.readlink("/proc/%d/fd/%d" % (pid, i))
        except OSError as e:
            fds[i] = "erro: %r" % e
    diga("descritores do residente: %s" % fds)
    # o readlink mostra o /dev/null DO CHROOT com o prefixo
    # do ponto de montagem no host (/tmp/r109/dev/null) - e o
    # mesmo dispositivo; o que importa e terminar em /dev/null
    diga("OK(item3): fd 0/1/2 todos em /dev/null"
         if all(v.endswith("/dev/null") for v in fds.values())
         else "FALHA(item3): algum fd nao esta em /dev/null")
    os.kill(pid, signal.SIGKILL)
    diga("(residente encerrado pela bancada)")

try:
    n_timeout = len([l for l in open(H + "/timeout.log")
                     if l.strip()])
except OSError:
    n_timeout = 0
diga("chamadas ao timeout: %d (esperado 1 - so a fase 1)" % n_timeout)
diga("OK(item3): timeout so na fase 1" if n_timeout == 1
     else "FALHA(item3): timeout chamado %d vezes" % n_timeout)
try:
    with open(H + "/udhcpc.log") as f:
        diga("chamadas udhcpc: %s" % f.read().strip().replace("\n", " ; "))
except OSError:
    pass

with open(H + "/vereditos-fds.txt", "w") as f:
    f.write("\n".join(Linhas) + "\n")
falhas = [l for l in Linhas if l.startswith("FALHA")]
sys.exit(1 if falhas else 0)
