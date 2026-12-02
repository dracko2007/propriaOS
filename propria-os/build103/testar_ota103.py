#!/usr/bin/env python3
# Aceite build103 - ciclo OTA v9(estado da imagem 9.1.1) -> v10:
# motor 9.5, desktop 9.3.0, apps 9.3.2 (shell 9.5.2 e servicos
# 9.4.0 ja sao os do repo). Boot1: 9.1.1 pristine, semeia
# atualizar.conf -> repo-novo (v10) servido por HTTP local, roda
# atualizar. Boot2: confere as versoes aplicadas e o historico.
import os, re, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build103"
IMG = os.path.join(BASE, "teste-a-copia.img")
SER = os.path.join(BASE, "ser-103.sock")
MON = os.path.join(BASE, "mon-103.sock")
PORTA_HTTP = 8899

def mon_cmd(cmd, espera=0.4):
    try:
        m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        m.connect(MON); m.settimeout(3)
        m.sendall((cmd + "\n").encode()); time.sleep(espera); m.close()
    except OSError: pass

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "3072",
            "-hda", IMG,
            "-boot", "order=c", "-display", "none", "-vga", "std",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0",
            "-device", "e1000,netdev=n0",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None
        for _ in range(300):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SER); s.settimeout(2); self.sock = s; break
            except OSError: time.sleep(0.5)
        if self.sock is None: raise RuntimeError("serial nao conectou")
        self.buf = []; self.lock = threading.Lock(); self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()
        threading.Thread(target=self._digitador, daemon=True).start()
    def _digitador(self):
        # ISOLINUX da imagem de teste para no prompt 'boot:' mas
        # NAO ecoa no serial - digitacao CEGA por horario: 'lts'
        # aos ~35s e reforco aos ~130s somente se o serial ainda
        # estiver vazio (nada tinha aparecido). Se um dia o
        # prompt aparecer no serial, o gatilho classico tambem
        # vale. Teclas fora do isolinux sao inofensivas (caem no
        # console VGA, sem leitor).
        ini = time.time()
        feitos = set()
        while self.vivo and self.qemu.poll() is None:
            t = time.time() - ini
            tail = self.texto()[-3000:]
            gatilho = re.search(r"boot:\s*$", tail) and "propria> " not in tail[-500:]
            cego = False
            for marca in (35, 130, 360, 600, 900, 1200):
                if t > marca and marca not in feitos and len(self.texto()) == 0:
                    cego = True
            if gatilho or cego:
                for k in ("l", "t", "s"):
                    mon_cmd("sendkey " + k, 0.25)
                mon_cmd("sendkey ret", 0.5)
                for marca in (35, 130, 360, 600, 900, 1200):
                    if t > marca: feitos.add(marca)
                time.sleep(5)
                continue
            time.sleep(3)
    def _leitor(self):
        log = open(os.path.join(BASE, "logs", "serial-ota.txt"), "ab")
        while self.vivo:
            try:
                b = self.sock.recv(4096)
                if not b: break
                log.write(b); log.flush()
                with self.lock: self.buf.append(b.decode("utf-8", "replace"))
            except (socket.timeout, TimeoutError): continue
            except OSError: break
        log.close()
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
        try: self.sock.sendall((s + "\n").encode())
        except OSError: pass
    def desligar(self):
        self.enviar("poweroff")
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()

def root_cmd(g, cmd, marcador, timeout=90):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def shell_cmd(g, cmd, trecho, timeout=120):
    antes = len(g.texto())
    g.enviar(cmd)
    ok = g.esperar_delta(trecho, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def abrir_shell(g, timeout=300):
    antes = len(g.texto())
    g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
    return g.esperar_delta("propria> ", timeout, antes)

os.makedirs(os.path.join(BASE, "logs"), exist_ok=True)
httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"],
                         cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
# IMG ja existe: combinada de TESTE 9.1.1 recem-construida
# (build_combined.py sobre a ISO -teste do build101 + fixture
# dadosdisco2) - NAO recopiar por cima.

try:
    print("=== BOOT 1: 9.1.1 pristine -> atualizar v10 ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell 9.1.1 abriu", g.esperar("propria> ", 1800))
        g.enviar("sair")
        nota("boot1: root de teste", g.esperar("MODO TESTE", 60))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 180)
        nota("boot1: aplicar-senha", okh and "concluido" in segh)
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/repo-novo\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF")
        nota("boot1: atualizar.conf -> repo v10", ok)
        nota("boot1: shell reabriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 2400)
        nota("atualizar v10: baixou e avisou", ok)
        nota("atualizar v10: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v10: motor -> 9.5", "-> 9.5" in seg)
        nota("atualizar v10: desktop -> 9.3.0", "-> 9.3.0" in seg)
        nota("atualizar v10: apps -> 9.3.2", "-> 9.3.2" in seg)
        nota("atualizar v10: shell -> 9.5.2", "-> 9.5.2" in seg)
        nota("atualizar v10: servicos -> 9.4.0", "-> 9.4.0" in seg)
        print("SEG-ATUALIZAR-V10:", seg[-800:], flush=True)
        with open(os.path.join(BASE, "logs", "ota-boot1.txt"), "w") as f:
            f.write(g.texto())
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()
    nota("boot1: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 2: v10 aplicado ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu (v10 aplicado, boot-ok)", g.esperar("propria> ", 1800))
        g.enviar("sair")
        nota("boot2: root de teste", g.esperar("MODO TESTE", 60))
        ok, seg = root_cmd(g,
            "for c in motor shell desktop servicos apps; do printf '%s=' $c; "
            "cat /opt/propria/dados/.sistema/componentes/$c/versao.txt; done; echo FIMVER", "FIMVER2", 120)
        nota("boot2: versoes aplicadas (motor 9.5, desktop 9.3.0, apps 9.3.2)",
             all(x in seg for x in ("motor=9.5", "shell=9.5.2", "desktop=9.3.0",
                                    "servicos=9.4.0", "apps=9.3.2")))
        print("SEG-VER:", seg[-400:], flush=True)
        nota("boot2: shell reabriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "atualizar historico", "manifesto 10", 180)
        nota("boot2: historico registra o manifesto 10", ok)
        print("SEG-HIST:", seg[-500:], flush=True)
        with open(os.path.join(BASE, "logs", "ota-boot2.txt"), "w") as f:
            f.write(g.texto())
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()
    nota("boot2: VM desligou", g.qemu.poll() is not None)
finally:
    httpd.terminate()

ok = sum(1 for _, r in resultados if r)
print("RESULTADO-OTA103: %d/%d" % (ok, len(resultados)), flush=True)
