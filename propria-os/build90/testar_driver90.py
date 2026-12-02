import os, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build90"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.0-combinada-teste.img"
IMG = os.path.join(BASE, "teste-driver.img")
SER = os.path.join(BASE, "ser-drv.sock")
MON = os.path.join(BASE, "mon-drv.sock")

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

    def esperar_delta(self, trecho, timeout, desde):
        ini = time.time()
        while time.time() - ini < timeout:
            if trecho in self.texto()[desde:]: return True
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

def root_cmd(g, cmd, marcador, timeout=60):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:]

httpd = subprocess.Popen(
    ["python3", "-m", "http.server", "8899", "--bind", "0.0.0.0"],
    cwd=BASE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG):
    os.remove(IMG)
shutil.copyfile(ORIG, IMG)

try:
    g = Guest()
    try:
        nota("shell abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("root de teste", g.esperar("MODO TESTE", 60))
        ok, seg = root_cmd(g, "apk info doas >/dev/null 2>&1 && echo DOAS-JA || echo DOAS-AUSENTE; "
            "mkdir -p /opt/propria/dados/.config && "
            "printf 'repositorio=http://10.0.2.2:8899/repo-driver\\n' > /opt/propria/dados/.config/atualizar.conf",
            "FIMPRE")
        nota("doas ausente antes do atualizar", ok and "DOAS-AUSENTE" in seg)
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar("propria> ", 60)
        antes = len(g.texto())
        g.enviar("atualizar")
        ok = g.esperar_delta("Sistema atualizado", 600, antes)
        seg = g.texto()[antes:]
        print("SEG-DRV:", seg[-1200:], flush=True)
        nota("atualizar concluiu (sem componentes novos)", ok)
        nota("driver detectado (8086:100e casou)", "Driver compativel detectado" in seg)
        nota("apk instalou o doas (saida do apk no atualizar)",
             "(1/1) Installing doas" in seg or "Installing doas" in seg)
        g.enviar("sair")
        g.esperar("MODO TESTE", 60)
        ok, seg = root_cmd(g, "apk info doas | head -2; ls -la /usr/bin/doas", "FIMDRV")
        print("SEG-DRV2:", seg[-500:], flush=True)
        nota("apk info confirma doas instalado", ok and "doas" in seg and "/usr/bin/doas" in seg)
    finally:
        g.desligar()
finally:
    httpd.terminate()

ok = sum(1 for _, r in resultados if r)
print(f"RESULTADO DRIVER: {ok}/{len(resultados)}")
