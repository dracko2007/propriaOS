# Aceite build102: shell 9.5.1 (comandos desligar/reiniciar) via OTA v8.
# Boot1: 9.1 pristine -> atualizar p/ o repo v7 (manifesto v7 atual).
# Boot2: v7 aplicado; semeia o manifesto v7 guardado (estado fiel de
#   uma maquina "no v7": 7.json + indice.txt), aponta o repo p/ v8 e
#   roda atualizar: assinatura OK, corrente conferida, baixa SO o
#   shell 9.5.1, historico 7+8 integro.
# Boot3: shell 9.5.1 aplicado: ajuda lista desligar/reiniciar,
#   regressoes (versao/agora), 'reiniciar' reinicia a VM de verdade
#   (prompt volta no MESMO processo QEMU, sem -no-reboot) e
#   'desligar' encerra o processo QEMU.
import os, re, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build102"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.1-combinada-teste.img"
IMG = os.path.join(BASE, "teste-shell951.img")
SER = os.path.join(BASE, "ser-102.sock")
MON = os.path.join(BASE, "mon-102.sock")
PORTA_HTTP = 8902
SHA_V7 = "5cd8f5b688216ba2aee76f4d33431fc6a2f78e06d159f2d01f25eb8ddb7311e7"
SHA_V8 = "aa36358b4c45e1e3232eb51e3ac4179d0b938878dc80f81760251cf91a72052e"

resultados = []
def nota(nome, ok):
    resultados.append((nome, bool(ok)))
    print(("OK: " if ok else "FALHOU: ") + nome, flush=True)

class Guest:
    def __init__(self):
        for pth in (SER, MON):
            if os.path.exists(pth): os.unlink(pth)
        self.qemu = subprocess.Popen([
            "/home/hatch/workspace/tools/qemu", "-m", "2048",
            "-hda", IMG,
            "-boot", "order=c", "-display", "none",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0",
            "-device", "e1000,netdev=n0",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.sock = None
        for _ in range(100):
            try:
                s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                s.connect(SER); s.settimeout(2); self.sock = s; break
            except OSError: time.sleep(0.2)
        if self.sock is None: raise RuntimeError("serial nao conectou")
        self.buf = []; self.lock = threading.Lock(); self.vivo = True
        threading.Thread(target=self._leitor, daemon=True).start()
    def _leitor(self):
        while self.vivo:
            try:
                b = self.sock.recv(4096)
                if not b: break
                with self.lock: self.buf.append(b.decode("utf-8", "replace"))
            except (socket.timeout, TimeoutError): continue
            except OSError: break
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
    def enviar(self, s): self.sock.sendall((s + "\n").encode())
    def desligar(self):
        try: self.enviar("poweroff")
        except OSError: pass
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 120: time.sleep(1)
        self.vivo = False
        if self.qemu.poll() is None: self.qemu.kill()
    def matar(self):
        self.vivo = False; self.qemu.terminate()
        try: self.qemu.wait(timeout=10)
        except subprocess.TimeoutExpired: self.qemu.kill()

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

os.makedirs(os.path.join(BASE, "srv"), exist_ok=True)
for nome, alvo in (("v7", "/home/hatch/workspace/propria-os/build100/repo"),
                   ("v8", os.path.join(BASE, "repo"))):
    link = os.path.join(BASE, "srv", nome)
    if os.path.islink(link): os.unlink(link)
    if not os.path.exists(link): os.symlink(alvo, link)
httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"],
                         cwd=os.path.join(BASE, "srv"),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)

try:
    print("=== BOOT 1: 9.1 pristine -> atualizar v7 ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell 9.1 abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("boot1: root de teste", g.esperar("MODO TESTE", 60))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 180)
        nota("boot1: aplicar-senha", okh and "concluido" in segh)
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/v7\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF")
        nota("boot1: atualizar.conf -> repo v7", ok)
        nota("boot1: shell reabriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 1200)
        nota("atualizar v7: baixou e avisou", ok)
        nota("atualizar v7: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v7: shell -> 9.5.0", "shell: " in seg and "-> 9.5.0" in seg)
        nota("atualizar v7: servicos -> 9.4.0", "-> 9.4.0" in seg)
        print("SEG-ATUALIZAR-V7:", seg[-600:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()
    nota("boot1: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 2: v7 aplicado -> atualizar v8 (so shell) ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu (v7 aplicado, boot-ok)", g.esperar("propria> ", 900))
        g.enviar("sair")
        nota("boot2: root de teste", g.esperar("MODO TESTE", 60))
        ok, seg = root_cmd(g,
            "for c in motor shell desktop servicos apps; do printf '%s=' $c; "
            "cat /opt/propria/dados/.sistema/componentes/$c/versao.txt; done; echo FIMVER", "FIMVER2", 120)
        nota("boot2: componentes nas versoes do v7",
             all(x in seg for x in ("motor=9.4", "shell=9.5.0", "desktop=9.2.2",
                                    "servicos=9.4.0", "apps=9.3.1")))
        print("SEG-VER:", seg[-400:], flush=True)
        ok, seg = root_cmd(g,
            "mkdir -p /opt/propria/dados/.sistema/manifestos; "
            "wget -q -O /opt/propria/dados/.sistema/manifestos/7.json "
            "http://10.0.2.2:%d/v7/manifesto.json; "
            "printf '7.json=%s\\n' > /opt/propria/dados/.sistema/manifestos/indice.txt; "
            "sha256sum /opt/propria/dados/.sistema/manifestos/7.json; echo FIMSEED" % (PORTA_HTTP, SHA_V7),
            "FIMSEED2", 120)
        nota("boot2: manifesto v7 guardado semeado (sha confere)", ok and SHA_V7 in seg)
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/v8\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF8")
        nota("boot2: atualizar.conf -> repo v8", ok)
        nota("boot2: shell 9.5.0 reabriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 120)
        nota("boot2: historico pre-v8 integro (ancora v7)", ok and "manifesto 7" in seg)
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 600)
        nota("atualizar v8: baixou e avisou", ok)
        nota("atualizar v8: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v8: corrente conferida (anterior=v7)", "encadeamento conferido" in seg)
        nota("atualizar v8: SO o shell mudou (9.5.0 -> 9.5.1)",
             "shell: 9.5.0 -> 9.5.1" in seg and "-> 9.4.0" not in seg
             and "-> 9.3.1" not in seg and "-> 9.2.2" not in seg)
        nota("atualizar v8: plano lista so 'shell 9.5.1'", "- shell 9.5.1" in seg)
        print("SEG-ATUALIZAR-V8:", seg[-700:], flush=True)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 120)
        nota("boot2: historico 7+8 integro", ok and "manifesto 7" in seg and "manifesto 8" in seg)
        print("SEG-HIST8:", seg[-400:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()
    nota("boot2: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 3: shell 9.5.1 - ajuda, regressao, reiniciar, desligar ===", flush=True)
    g = Guest()
    try:
        nota("boot3: shell abriu (9.5.1 aplicado, boot-ok)", g.esperar("propria> ", 900))
        ok, seg = shell_cmd(g, "versao", "Propria OS 9.1", 60)
        nota("regressao: versao responde", ok)
        ok, seg = shell_cmd(g, "ajuda", "reiniciar - reinicia a maquina", 60)
        nota("ajuda: lista reiniciar", ok)
        nota("ajuda: lista desligar", "desligar  - desliga a maquina" in seg)
        ok, seg = shell_cmd(g, "agora", "20", 60)
        nota("regressao: agora responde", ok)
        antes = len(g.texto())
        g.enviar("reiniciar")
        okmsg = g.esperar_delta("Reiniciando o Propria OS...", 60, antes)
        nota("reiniciar: mensagem do shell", okmsg)
        okboot = g.esperar_delta("propria> ", 900, antes)
        nota("reiniciar: a VM reiniciou de verdade (prompt voltou)", okboot)
        nota("reiniciar: processo QEMU segue vivo", g.qemu.poll() is None)
        ok, seg = shell_cmd(g, "versao", "Propria OS 9.1", 60)
        nota("pos-reiniciar: shell responde (versao)", ok)
        antes = len(g.texto())
        g.enviar("desligar")
        okmsg = g.esperar_delta("Desligando o Propria OS...", 60, antes)
        nota("desligar: mensagem do shell", okmsg)
        ini = time.time()
        while g.qemu.poll() is None and time.time() - ini < 180: time.sleep(1)
        nota("desligar: a VM desligou de verdade (QEMU encerrou)", g.qemu.poll() is not None)
        g.vivo = False
    finally:
        if g.qemu.poll() is None: g.matar()
finally:
    httpd.terminate()
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO: %d/%d ===" % (ok, len(resultados)), flush=True)
    with open(os.path.join(BASE, "logs", "aceite102.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO: %d/%d ===\n" % (ok, len(resultados)))
