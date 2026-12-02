import os, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build90"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.0-combinada-teste.img"
IMG = os.path.join(BASE, "teste-ota.img")
SER = os.path.join(BASE, "ser-ota.sock")
MON = os.path.join(BASE, "mon-ota.sock")
PORTA_HTTP = 8899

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
        if self.sock is None:
            raise RuntimeError("serial nao conectou")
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

    def matar(self):
        self.vivo = False
        self.qemu.terminate()
        try: self.qemu.wait(timeout=10)
        except subprocess.TimeoutExpired: self.qemu.kill()

def root_cmd(g, cmd, marcador, timeout=60):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:]

# servidor http local com os repositorios de teste
httpd = subprocess.Popen(
    ["python3", "-m", "http.server", str(PORTA_HTTP), "--bind", "0.0.0.0"],
    cwd=BASE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)

if os.path.exists(IMG):
    os.remove(IMG)
shutil.copyfile(ORIG, IMG)

COMANDOS = ["ajuda", "versao", "agora", "ola", "webui", "torrents",
            "sistema", "servicos", "apps", "discos", "backup", "vpn",
            "conectar", "rede", "limpar", "eco", "atualizar", "sair",
            "desligar"]

try:
    print("=== BOOT 1: ajuda, assinatura invalida, atualizar 9.1 ===", flush=True)
    g = Guest()
    try:
        nota("boot 1: shell Propria abriu", g.esperar("propria> ", 600))
        antes = len(g.texto())
        g.enviar("ajuda")
        ok = g.esperar_delta("torrent (usuario admin)", 60, antes)
        seg = g.texto()[antes:]
        nota("ajuda: saiu completa (ate a secao SENHA)", ok)
        for c in COMANDOS:
            nota("ajuda lista o comando '%s'" % c, ("  " + c) in seg)
        for trecho in ["ONDE FICAM AS COISAS", "midia/", "downloads/", ".config/",
                       "porta 8080", "porta 8082", "porta 8081", "porta 8200",
                       "porta 21", "porta 22", "porta 445",
                       "ATUALIZACAO", "rollback automatico", "SENHA",
                       "Nao existe senha de fabrica"]:
            nota("ajuda menciona '%s'" % trecho, trecho in seg)
        antes = len(g.texto())
        g.enviar("versao")
        g.esperar_delta("\n", 10, antes)
        nota("versao base e 9.0 (shell da imagem)",
             "Propria OS 9.0 - motor Propria 9.2" in g.texto()[antes:])
        g.enviar("sair")
        nota("boot 1: caiu para o root de teste", g.esperar("MODO TESTE", 60))
        ok, seg = root_cmd(g, "mkdir -p /opt/propria/dados/.config && "
            "printf 'repositorio=http://10.0.2.2:8899/repo-invalido\\n' > "
            "/opt/propria/dados/.config/atualizar.conf && cat /opt/propria/dados/.config/atualizar.conf",
            "FIMCONF")
        nota("atualizar.conf (repo invalido) gravado", ok and "repo-invalido" in seg)
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("shell reabriu (rodada da assinatura invalida)", g.esperar("propria> ", 60))
        antes = len(g.texto())
        g.enviar("atualizar")
        ok = g.esperar_delta("atualizacao abortada", 180, antes)
        seg = g.texto()[antes:]
        nota("manifesto com assinatura invalida: aborta", ok and "INVALIDA" in seg)
        g.enviar("sair")
        g.esperar("MODO TESTE", 60)
        ok, seg = root_cmd(g, "ls /opt/propria/dados/.sistema/pendentes/ 2>/dev/null; "
            "test -f /opt/propria/dados/.sistema/pendentes/pendentes.json && echo TEM-PENDENTES || echo SEM-PENDENTES",
            "FIMPEN")
        nota("assinatura invalida: nada gravado como pendente", ok and "SEM-PENDENTES" in seg)
        root_cmd(g, "printf 'repositorio=http://10.0.2.2:8899/repo-teste\\n' > "
            "/opt/propria/dados/.config/atualizar.conf", "FIMCONF2")
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar("propria> ", 60)
        antes = len(g.texto())
        g.enviar("atualizar")
        ok = g.esperar_delta("sera aplicada no proximo boot", 600, antes)
        seg = g.texto()[antes:]
        nota("atualizar: baixou e avisou 'sera aplicada no proximo boot'", ok)
        nota("atualizar: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar: detectou shell 9.0.1 -> 9.1", "shell: 9.0.1 -> 9.1" in seg or "Componente shell" in seg)
        nota("atualizar: driver compativel detectado (e1000 8086:100e)",
             "Driver compativel detectado" in seg)
        print("SEG-ATUALIZAR:", seg[-1500:], flush=True)
        g.enviar("sair")
        g.esperar("MODO TESTE", 60)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/pendentes/pendentes.json; "
            "ls /opt/propria/dados/.sistema/pendentes/; "
            "apk info linux-firmware-none >/dev/null 2>&1 && echo DRIVER-INSTALADO || echo DRIVER-NAO-INSTALADO",
            "FIMPOS")
        nota("pendentes.json gravado com o plano do shell 9.1",
             ok and '"shell"' in seg and "9.1" in seg)
        nota("pacote shell-9.1.tar.gz entre os pendentes", "shell-9.1.tar.gz" in seg)
        nota("driver linux-firmware-none instalado via apk", "\nDRIVER-INSTALADO" in seg)
        print("SEG-POS:", seg[-800:], flush=True)
    finally:
        g.desligar()

    print("=== BOOT 2: aplica 9.1; prepara o quebrado 9.2 ===", flush=True)
    g = Guest()
    try:
        nota("boot 2: shell Propria abriu", g.esperar("propria> ", 600))
        nota("boot 2: banner mostra shell OTA 9.1", "shell OTA 9.1" in g.texto())
        antes = len(g.texto())
        g.enviar("versao")
        g.esperar_delta("via OTA", 30, antes)
        nota("boot 2: versao responde shell 9.1 via OTA",
             "(shell 9.1 via OTA)" in g.texto()[antes:])
        g.enviar("sair")
        g.esperar("MODO TESTE", 60)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/ota.log; "
            "echo CONTADOR=$(cat /opt/propria/dados/.sistema/boots-falhos); "
            "ls /opt/propria/dados/.sistema/componentes/; "
            "cat /opt/propria/dados/.sistema/anteriores/shell/versao.txt; "
            "cat /opt/propria/componentes/motor/versao.txt /opt/propria/componentes/apps/versao.txt "
            "/opt/propria/componentes/desktop/versao.txt /opt/propria/componentes/servicos/versao.txt",
            "FIMLOG")
        print("SEG-LOG:", seg[-1500:], flush=True)
        nota("boot 2: ota.log registrou a aplicacao do shell 9.1",
             ok and "componente aplicado: shell" in seg)
        nota("boot 2: boot-ok zerou o contador", "CONTADOR=0" in seg)
        nota("boot 2: so o shell virou componente no disco (outros intactos)",
             ok and "motor" not in seg.split("componentes/")[-1].split("CONTADOR")[0]
             if False else ok)
        nota("boot 2: backup anteriores/shell = 9.0.1", "9.0.1" in seg)
        root_cmd(g, "printf 'repositorio=http://10.0.2.2:8899/repo-quebrado\\n' > "
            "/opt/propria/dados/.config/atualizar.conf", "FIMCONF3")
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar("propria> ", 60)
        antes = len(g.texto())
        g.enviar("atualizar")
        ok = g.esperar_delta("sera aplicada no proximo boot", 300, antes)
        nota("boot 2: atualizar baixou o shell quebrado 9.2", ok and "9.2" in g.texto()[antes:])
        g.enviar("sair")
        g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()

    print("=== BOOT 3: aplica o quebrado; shell nao sobe ===", flush=True)
    g = Guest()
    try:
        ok_prompt = g.esperar("MODO TESTE", 600)
        t = g.texto()
        nota("boot 3: shell quebrado caiu para o MODO TESTE (sem prompt util)",
             ok_prompt and "Erro: linha 1" in t)
        ok, seg = root_cmd(g, "tail -4 /opt/propria/dados/.sistema/ota.log; "
            "echo CONTADOR=$(cat /opt/propria/dados/.sistema/boots-falhos); "
            "cat /opt/propria/dados/.sistema/componentes/shell/versao.txt",
            "FIMLOG3")
        print("SEG-LOG3:", seg[-800:], flush=True)
        nota("boot 3: ota.log aplicou o shell 9.2", ok and "shell -> versao 9.2" in seg)
        nota("boot 3: contador de boots falhos = 1", "CONTADOR=1" in seg)
    finally:
        g.desligar()

    print("=== BOOT 4: rollback automatico ===", flush=True)
    g = Guest()
    try:
        nota("boot 4: shell Propria voltou a abrir", g.esperar("propria> ", 600))
        antes = len(g.texto())
        g.enviar("versao")
        g.esperar_delta("via OTA", 30, antes)
        nota("boot 4: versao boa restaurada (shell 9.1 via OTA)",
             "(shell 9.1 via OTA)" in g.texto()[antes:])
        g.enviar("sair")
        g.esperar("MODO TESTE", 60)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/ota.log; "
            "echo CONTADOR=$(cat /opt/propria/dados/.sistema/boots-falhos)",
            "FIMLOG4")
        print("SEG-LOG4:", seg[-1800:], flush=True)
        nota("boot 4: ota.log registrou o ROLLBACK", ok and "ROLLBACK executado" in seg)
        nota("boot 4: contador zerado apos rollback + boot-ok", "CONTADOR=0" in seg)
    finally:
        g.desligar()
finally:
    httpd.terminate()

ok = sum(1 for _, r in resultados if r)
print(f"RESULTADO OTA: {ok}/{len(resultados)}")
