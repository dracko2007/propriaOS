#!/usr/bin/env python3
# Etapa 9: sobe o Server (disco build98/diag6, edicao Server ja aplicada,
# alice/bruno criados) com 2 NICs: n0=user (controle/hostfwd 3389->13399),
# n1=socket mcast (segmento do aceite, IP estatico 10.99.0.2/24).
# Espera o servidor.sh terminar (xrdp+Nextcloud instalados no boot) e
# grava logs/server-ready.txt. Fica vivo ate receber 'poweroff' manual
# ou ser morto; o aceite usa os sockets ser/mon.
import os, re, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build99"
IMG = os.path.join(BASE, "server99.img")
SER = os.path.join(BASE, "ser-server.sock")
MON = os.path.join(BASE, "mon-server.sock")
LOG = open(os.path.join(BASE, "logs", "server-serial.log"), "w", buffering=1)

for p in (SER, MON):
    if os.path.exists(p): os.unlink(p)
qemu = subprocess.Popen([
    "/home/hatch/workspace/tools/qemu", "-m", "3072", "-smp", "2",
    "-hda", IMG, "-boot", "order=c", "-display", "none",
    "-serial", f"unix:{SER},server,nowait",
    "-monitor", f"unix:{MON},server,nowait",
    "-netdev", "user,id=n0,hostfwd=tcp::13399-:3389",
    "-device", "e1000,netdev=n0",
    "-netdev", "socket,id=n1,mcast=230.0.0.1:12399",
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
if esperar("propria> ", 900):
    print("shell ok", flush=True)
    enviar("sair")
    if esperar("MODO TESTE", 120):
        print("root ok", flush=True)
        ok, seg = cmd("ifconfig eth1 10.99.0.2 netmask 255.255.255.0 up; ifconfig eth1; id alice; id bruno; ls /opt/propria/dados/usuarios/alice/ /opt/propria/dados/usuarios/bruno/", "FIMIP", 120)
        print("IP/USERS:", seg[-800:], flush=True)
        ini = time.time(); pronto = False
        while time.time() - ini < 3300 and not pronto:
            ok, seg = cmd("grep -c 'servidor.sh fim' /opt/propria/dados/.sistema/server.log; netstat -ltn 2>/dev/null | grep ':3389 '", "FIMRDY", 120)
            pronto = ":3389" in seg and not re.search(r"\n0\n", seg)
            if not pronto: time.sleep(45)
        print("RDP pronto:", pronto, flush=True)
        ok, seg = cmd("netstat -ltn; echo ===; cat /opt/propria/dados/.sistema/server.log | tail -5", "FIMFIM", 120)
        print("FINAL:", seg[-1200:], flush=True)
        with open(os.path.join(BASE, "logs", "server-ready.txt"), "w") as f:
            f.write("pronto=%s\n%s\n" % (pronto, seg[-1200:]))
    else:
        print("sem root MODO TESTE", flush=True)
else:
    print("shell nao abriu", flush=True)
# mantem a VM viva para o aceite
while qemu.poll() is None:
    time.sleep(5)
print("qemu encerrou", flush=True)
