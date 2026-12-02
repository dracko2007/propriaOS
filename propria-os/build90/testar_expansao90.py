import os, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build90"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.0-combinada-teste.img"
IMG = os.path.join(BASE, "teste-expansao.img")
SER = os.path.join(BASE, "ser-exp.sock")
MON = os.path.join(BASE, "mon-exp.sock")

resultados = []
def nota(nome, ok):
    resultados.append((nome, ok))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth):
                os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "2048",
            "-hda", IMG, "-boot", "order=c",
            "-display", "none",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-no-reboot",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None
        for _ in range(100):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SER); s.settimeout(2); self.sock = s; break
            except OSError:
                time.sleep(0.2)
        self.buf = []; self.lock = threading.Lock(); self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()

    def _leitor(self):
        while self.vivo:
            try:
                b = self.sock.recv(4096)
                if not b: break
                with self.lock:
                    self.buf.append(b.decode("utf-8", "replace"))
            except (socket.timeout, TimeoutError):
                continue
            except OSError:
                break

    def texto(self):
        with self.lock: return "".join(self.buf)

    def esperar(self, trecho, timeout):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto(): return True
            if self.qemu.poll() is not None: return False
            time.sleep(0.5)
        return False

    def enviar(self, s):
        self.sock.sendall((s + "\n").encode())

    def desligar(self):
        try: self.enviar("poweroff")
        except OSError: pass
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 90:
            time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()

def root_cmd(g, cmd, marcador, timeout=90):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ini = time.time()
    while time.time() - ini < timeout:
        if ("\n" + marcador) in g.texto()[antes:]:
            return True, g.texto()[antes:]
        time.sleep(0.5)
    return False, g.texto()[antes:]

# disco de 6 GiB com a imagem combinada de 2 GiB gravada no inicio
if os.path.exists(IMG):
    os.remove(IMG)
with open(IMG, "wb") as f:
    f.truncate(6 * 1024 ** 3)
subprocess.run(["dd", f"if={ORIG}", f"of={IMG}", "bs=1M",
                "conv=notrunc", "status=none"], check=True)

for boot in (1, 2):
    print(f"=== EXPANSAO BOOT {boot} ===", flush=True)
    g = Guest()
    try:
        nota(f"boot {boot}: shell abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota(f"boot {boot}: root de teste", g.esperar("MODO TESTE", 60))
        ok, seg = root_cmd(g, "df -m /opt/propria/dados; grep sda /proc/partitions; "
                              "grep expansao /opt/propria/dados/.sistema/ota.log",
                           "FIMEXP")
        print("SEG-EXP:", seg[-1200:], flush=True)
        # df -m: total da particao de dados deve passar de 5000 MiB
        grande = False
        for linha in seg.splitlines():
            partes = linha.split()
            if len(partes) >= 2 and partes[-1] == "/opt/propria/dados" or \
               (len(partes) >= 6 and partes[5] == "/opt/propria/dados"):
                try: grande = int(partes[1]) > 5000
                except ValueError: pass
        nota(f"boot {boot}: filesystem de dados > 5000 MiB (expandiu p/ ~6 GiB)", grande)
        if boot == 1:
            nota("boot 1: ota.log registrou a expansao", ok and "esticada" in seg)
        else:
            nota("boot 2: nenhuma nova expansao (idempotente)",
                 ok and seg.count("esticada") == 1)
    finally:
        g.desligar()

ok = sum(1 for _, r in resultados if r)
print(f"RESULTADO EXPANSAO: {ok}/{len(resultados)}")
