#!/usr/bin/env python3
# Etapa 9 - Server (boot 3, SOZINHO na CPU): sobe o disco diag6,
# aplica 10.99.0.2 na eth1 (socket listen :12399) e acompanha o
# servidor.sh ate o marcador de fim, coletando a cada rodada:
# contagem do marcador (padrao dividido p/ nao casar com o eco),
# existencia do Xvnc, cauda do server.log e do xrdp-sesman.log.
# Ao concluir, grava logs/servidor-fim.txt e fica idle.
import os, re, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99"
IMG = os.path.join(BASE, "server99.img")
SER = os.path.join(BASE, "ser-server3.sock")
MON = os.path.join(BASE, "mon-server3.sock")
LOG = open(os.path.join(BASE, "logs", "server3-serial.log"), "w", buffering=1)

for p in (SER, MON):
    if os.path.exists(p): os.unlink(p)
qemu = subprocess.Popen([
    "/home/hatch/workspace/tools/qemu", "-m", "2816", "-smp", "2",
    "-hda", IMG, "-boot", "order=c", "-display", "none", "-accel", "tcg,tb-size=128",
    "-serial", f"unix:{SER},server,nowait",
    "-monitor", f"unix:{MON},server,nowait",
    "-netdev", "user,id=n0,hostfwd=tcp::13399-:3389",
    "-device", "e1000,netdev=n0",
    "-netdev", "socket,id=n1,listen=:12399",
    "-device", "e1000,netdev=n1", "-no-reboot",
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

sock = None
for _ in range(150):
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.connect(SER); s.settimeout(2); sock = s; break
    except OSError: time.sleep(0.2)
buf = []; lock = threading.Lock(); vivo = [True]
def leitor():
    while vivo[0]:
        try:
            b = sock.recv(4096)
            if not b: break
            t = b.decode("utf-8", "replace")
            with lock: buf.append(t)
            LOG.write(t)
        except (socket.timeout, TimeoutError): continue
        except OSError: break
threading.Thread(target=leitor, daemon=True).start()
def texto():
    with lock: return "".join(buf)
def esperar(trecho, timeout, desde=0):
    ini = time.time()
    while time.time() - ini < timeout:
        if trecho in texto()[desde:]: return True
        if qemu.poll() is not None: return False
        time.sleep(0.5)
    return False
def enviar(s): sock.sendall((s + "\n").encode())
def cmd(c, marcador, timeout=120):
    antes = len(texto())
    enviar(c + "; echo; echo " + marcador)
    ok = esperar("\n" + marcador, timeout, antes)
    return ok, texto()[antes:]

print("boot: esperando shell...", flush=True)
if not esperar("propria> ", 900):
    print("shell nao abriu", flush=True)
else:
    enviar("sair")
    esperar("MODO TESTE", 120)
    cmd("ifconfig eth1 10.99.0.2 netmask 255.255.255.0 up; date", "FIMIP3", 120)
    print("IP aplicado; acompanhando servidor.sh...", flush=True)
    ini = time.time(); fim = False; rodada = 0
    while time.time() - ini < 4200 and not fim:
        rodada += 1
        ok, seg = cmd("grep -c 'servidor.sh fi''m' /opt/propria/dados/.sistema/server.log; "
                      "ls /usr/bin/Xvnc 2>&1; tail -2 /opt/propria/dados/.sistema/server.log; "
                      "tail -3 /var/log/xrdp-sesman.log 2>/dev/null; free -m | head -2",
                      "FIMROD", 120)
        limpo = seg.replace("\r\n", "\n")
        m = re.search(r"\n([0-9]+)\n/usr/bin/Xvnc", limpo)
        print("rodada %d (t+%ds): %s" % (rodada, int(time.time() - ini),
              limpo[-700:].replace("\n", " | ")), flush=True)
        # o marcador deste boot: a contagem sobe em relacao a base
        # medida na 1a rodada (o log persiste entre boots)
        if m and rodada == 1:
            globals()["BASE_FIM"] = int(m.group(1))
        fim = bool(m) and int(m.group(1)) > globals().get("BASE_FIM", 1 << 30)
        if not fim: time.sleep(60)
    print("servidor.sh fim (deste boot):", fim, flush=True)
    ok, seg = cmd("tail -6 /opt/propria/dados/.sistema/server.log; netstat -ltn | grep 3389; "
                  "ls -la /etc/xrdp/startwm.sh; head -3 /var/log/xrdp-sesman.log",
                  "FIMDIAG", 120)
    print("DIAG:", seg[-1500:], flush=True)
    with open(os.path.join(BASE, "logs", "servidor-fim.txt"), "w") as f:
        f.write("fim=%s\n%s\n" % (fim, seg[-1500:]))
while qemu.poll() is None:
    time.sleep(5)
print("qemu encerrou", flush=True)
