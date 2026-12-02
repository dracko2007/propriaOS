import subprocess, threading, time

IMG = "/home/hatch/workspace/propria-os/propria-os-8.9-combinada-teste.img"
cmd = ["qemu-system-x86_64", "-m", "2048", "-hda", IMG,
       "-boot", "order=c", "-nographic", "-no-reboot", "-monitor", "none"]
p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT)
buf = []
lock = threading.Lock()

def leitor():
    while True:
        b = p.stdout.read(1)
        if not b:
            break
        with lock:
            buf.append(b.decode("utf-8", "replace"))

threading.Thread(target=leitor, daemon=True).start()

def texto():
    with lock:
        return "".join(buf)

def esperar(trecho, timeout):
    ini = time.time()
    while time.time() - ini < timeout:
        if trecho in texto():
            return True
        if p.poll() is not None:
            return False
        time.sleep(0.5)
    return False

def enviar(s):
    p.stdin.write((s + "\n").encode())
    p.stdin.flush()

if esperar("propria> ", 480):
    enviar("sair")
    if esperar("MODO TESTE", 60):
        time.sleep(2)
        antes = len(texto())
        enviar("grep -c Password_PBKDF2 /opt/propria/dados/.qbit-profile/qBittorrent/config/qBittorrent.conf; grep -c Username /opt/propria/dados/.qbit-profile/qBittorrent/config/qBittorrent.conf; echo FIMSEED")
        esperar("\nFIMSEED", 40)
        print("SEEDSEG:", texto()[antes:], flush=True)
        antes = len(texto())
        enviar("netstat -tln | grep 8080; echo FIMNET")
        esperar("\nFIMNET", 40)
        print("NETSEG:", texto()[antes:], flush=True)
        antes = len(texto())
        enviar("wget -qO- --post-data 'username=admin&password=propria123' http://127.0.0.1:8080/api/v2/auth/login; echo rc=$? FIMWGET")
        esperar("FIMWGET", 60)
        print("WGETSEG:", texto()[antes:], flush=True)
        antes = len(texto())
        enviar("cd /opt/propria && QBIT_USER=admin QBIT_PASS=propria123 ./propria-c apps/cliente_torrent.propria; echo FIMCLI")
        esperar("\nFIMCLI", 90)
        print("CLISEG:", texto()[antes:], flush=True)
        enviar("poweroff")
        ini = time.time()
        while p.poll() is None and time.time() - ini < 60:
            time.sleep(0.5)
if p.poll() is None:
    p.kill()
print("FIMDIAG")
