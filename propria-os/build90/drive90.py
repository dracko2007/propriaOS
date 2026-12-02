import socket, subprocess, time, os

IMG = "/home/hatch/workspace/propria-os/build90/copia-visual.img"
BASE = "/home/hatch/workspace/propria-os/build90"
MON = os.path.join(BASE, "mon90.sock")
SER = os.path.join(BASE, "serial90.log")
PPM1 = os.path.join(BASE, "vt7-90.ppm")
PPM2 = os.path.join(BASE, "vt7-90b.ppm")
for pth in (MON, SER):
    if os.path.exists(pth):
        os.unlink(pth)

qemu = subprocess.Popen([
    "/home/hatch/workspace/tools/qemu", "-m", "2048",
    "-hda", IMG, "-boot", "order=c",
    "-display", "none",
    "-serial", f"file:{SER}",
    "-monitor", f"unix:{MON},server,nowait",
    "-no-reboot",
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def mon_connect():
    for _ in range(50):
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.connect(MON)
            s.settimeout(5)
            return s
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("monitor socket never appeared")

def cmd(s, c):
    s.sendall((c + "\n").encode())
    time.sleep(0.4)
    try:
        data = s.recv(65536)
    except socket.timeout:
        data = b""
    return data.decode(errors="replace")

def serial_text():
    try:
        with open(SER, "rb") as f:
            return f.read().decode(errors="replace")
    except OSError:
        return ""

try:
    s = mon_connect()
    cmd(s, "")
    t0 = time.time()
    ok = False
    while time.time() - t0 < 480:
        # Imagem de producao com disco fresco: o console para no
        # assistente ("Nova senha:"); a sessao grafica sobe em
        # paralelo. O shell ("propria>") so aparece pos-assistente.
        t = serial_text()
        if "propria>" in t or "Nova senha:" in t:
            ok = True
            break
        time.sleep(3)
    print("PROMPT/ASSISTENTE:", ok, "after", int(time.time() - t0), "s", flush=True)
    time.sleep(60)
    cmd(s, "sendkey ctrl-alt-f7")
    time.sleep(10)
    cmd(s, f"screendump {PPM1}")
    time.sleep(5)
    cmd(s, f"screendump {PPM2}")
    print("DONE", flush=True)
finally:
    qemu.terminate()
    try:
        qemu.wait(timeout=10)
    except subprocess.TimeoutExpired:
        qemu.kill()
