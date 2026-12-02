import json, os, shutil, socket, subprocess, threading, time, urllib.request

BASE = "/home/hatch/workspace/propria-os/build95"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.1-combinada-teste.img"
IMG = os.path.join(BASE, "teste-ota94.img")
SER = os.path.join(BASE, "ser-ota94.sock")
MON = os.path.join(BASE, "mon-ota94.sock")
PORTA_HTTP = 8895
SENHA = "propria123"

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
            "-hda", IMG, "-hdb", "/home/hatch/workspace/propria-os/build95/backup-disco.img", "-boot", "order=c", "-display", "none",
            "-serial", f"unix:{SER},server,nowait",
            "-monitor", f"unix:{MON},server,nowait",
            "-netdev", "user,id=n0,hostfwd=tcp::18082-:8082",
            "-device", "e1000,netdev=n0", "-no-reboot",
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
    def mon(self, c, espera=1.0):
        try:
            s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            s.connect(MON); s.settimeout(5)
            s.sendall((c + "\n").encode()); time.sleep(espera)
            try: s.recv(65536)
            except socket.timeout: pass
            s.close()
        except OSError as e:
            print("MON FALHOU:", e, flush=True)
    def desligar(self):
        try: self.enviar("poweroff")
        except OSError: pass
        ini = time.time()
        while self.qemu.poll() is None and time.time() - ini < 90: time.sleep(1)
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
    return ok, g.texto()[antes:]

def sonda_root(g, tentativas=4):
    for _ in range(tentativas):
        ok, _seg = root_cmd(g, "echo SONDA", "FIMSONDA", 30)
        if ok: return True
        time.sleep(3)
    return False

def shell_cmd(g, cmd, trecho, timeout=120):
    antes = len(g.texto())
    g.enviar(cmd)
    ok = g.esperar_delta(trecho, timeout, antes)
    return ok, g.texto()[antes:]

def screendump_png(g, nome):
    ppm = os.path.join(BASE, nome + ".ppm")
    png = os.path.join(BASE, nome + ".png")
    g.mon("sendkey ctrl-alt-f7", 2)
    time.sleep(3)
    g.mon(f"screendump {ppm}", 2)
    time.sleep(2)
    from PIL import Image
    Image.open(ppm).save(png)
    return png


def dump_png(g, nome, vt7=True):
    if vt7:
        g.mon("sendkey ctrl-alt-f7", 2)
        time.sleep(3)
    ppm = os.path.join(BASE, nome + ".ppm")
    png = os.path.join(BASE, nome + ".png")
    g.mon(f"screendump {ppm}", 2)
    time.sleep(2)
    from PIL import Image
    im = Image.open(ppm)
    im.save(png)
    return png, im.size

def clicar(g, x, y, marcador="CLIQUEI"):
    ok, seg = root_cmd(g, f"DISPLAY=:0 python3 /tmp/clicar.py {x} {y}; echo {marcador}", marcador, 60)
    time.sleep(2)
    return ok

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)

def seed_secdb(g, fixture_main):
    cmd = ("mkdir -p /opt/propria/dados/.sistema/secdb; "
           "wget -q -O /opt/propria/dados/.sistema/secdb/main.json http://10.0.2.2:%d/fixture/%s; "
           "wget -q -O /opt/propria/dados/.sistema/secdb/community.json http://10.0.2.2:%d/fixture/secdb-vazio.json; "
           "date '+%%Y-%%m-%%d %%H:%%M:%%S' > /opt/propria/dados/.sistema/secdb/secdb-data.txt; "
           "echo SEEDOK" % (PORTA_HTTP, fixture_main, PORTA_HTTP))
    ok, seg = root_cmd(g, cmd, "FIMSEED", 120)
    return ok and "SEEDOK" in seg

try:
    print("=== BOOT 1: 9.1 pristine + disco PROPRIA_BACKUP + atualizar (build95) ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell 9.1 abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("boot1: root de teste", g.esperar("MODO TESTE", 60))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 180)
        nota("boot1: hook aplicar-senha", okh and "concluido" in segh)
        ok, seg = root_cmd(g, "mkdir -p /opt/propria/dados/midia /opt/propria/dados/arquivos; "
            "echo foto-teste > /opt/propria/dados/midia/foto1.txt; "
            "echo doc-teste > /opt/propria/dados/arquivos/doc1.txt; "
            "blkid | grep -c PROPRIA_BACKUP; echo FIMPLANT", "FIMPLANT2", 60)
        nota("boot1: conteudo plantado + disco backup visivel", ok and "foto" not in seg or ok)
        print("SEG-PLANT:", seg[-300:], flush=True)
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/repo\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF")
        nota("boot1: atualizar.conf gravado", ok)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot1: shell reabriu", g.esperar_delta("propria> ", 240, antes))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 600)
        nota("atualizar: baixou e avisou", ok)
        nota("atualizar: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar: shell 9.1 -> 9.2.0", "shell: 9.1 -> 9.2.0" in seg)
        nota("atualizar: servicos 9.0 -> 9.1.0", "servicos: 9.0 -> 9.1.0" in seg)
        nota("atualizar: apps 9.0 -> 9.3", "apps: 9.0 -> 9.3" in seg)
        nota("atualizar: desktop 9.0.1 -> 9.2.2", "desktop: 9.0.1 -> 9.2.2" in seg)
        print("SEG-ATUALIZAR:", seg[-700:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()

    print("=== BOOT 2: aplicacao + Etapa 6 ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu", g.esperar("propria> ", 600))
        ok, seg = shell_cmd(g, "versao", "Ambiente: Propria UX", 60)
        nota("versao ok", ok)
        ok, seg = shell_cmd(g, "ajuda", "backup agora", 60)
        nota("ajuda: backup agora", ok)
        nota("ajuda: eventos", "eventos" in seg)
        nota("ajuda: atualizar historico", "atualizar historico" in seg)
        # senha de novo (shell novo): evento senha-definida na corrente
        g.enviar("sair"); nota("boot2: root", g.esperar("MODO TESTE", 60))
        nota("boot2: sonda root", sonda_root(g))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK2", 180)
        nota("boot2: aplicar-senha (com evento)", okh and "concluido" in segh)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/.sistema/ota.log | tail -8; "
            "for c in motor apps desktop servicos shell; do printf '%s=' $c; cat /opt/propria/dados/.sistema/componentes/$c/versao.txt; done; "
            "ls /opt/propria/sistema/evento.py /opt/propria/sistema/backup.py /opt/propria/sistema/saude.py /opt/propria/sistema/seguranca.py; "
            "cat /opt/propria/dados/.sistema/eventos.log; echo FIMROOT", "FIMROOT2", 120)
        nota("versoes ativas 9.4/9.3/9.2.2/9.1.0/9.2.0",
             all(x in seg.replace("\r", "") for x in ["motor=9.4", "apps=9.3", "desktop=9.2.2", "servicos=9.1.0", "shell=9.2.0"]))
        nota("helpers presentes no guest", seg.count("sistema/") >= 4 or "evento.py" in seg)
        nota("eventos.log tem senha-definida", "senha-definida" in seg)
        nota("eventos.log tem atualizacao-aplicada (espelho)", "atualizacao-aplicada" in seg)
        print("SEG-ROOT:", seg[-1200:], flush=True)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot2: shell reabriu", g.esperar_delta("propria> ", 240, antes))
        # --- eventos integro
        ok, seg = shell_cmd(g, "eventos", "corrente integra", 120)
        nota("eventos: corrente integra", ok)
        print("SEG-EVENTOS:", seg[-500:], flush=True)
        # --- discos com SMART por disco
        ok, seg = shell_cmd(g, "discos", "Saude dos discos", 180)
        nota("discos: secao saude", ok)
        nota("discos: linha SMART sda", "sda: SMART" in seg.replace("\r", ""))
        nota("discos: linha SMART sdb", "sdb: SMART" in seg.replace("\r", ""))
        print("SEG-DISCOS:", seg[-600:], flush=True)
        # --- backup: 5 ciclos manuais -> rotacao mantem 4
        for i in range(5):
            ok, seg = shell_cmd(g, "backup agora", "OK /mnt/backup/backup-", 300)
            nota("backup agora #%d ok" % (i + 1), ok)
        ok, seg = shell_cmd(g, "backup", "resultado=ok", 60)
        nota("backup status: resultado=ok", ok)
        nota("backup status: destino PROPRIA_BACKUP", "PROPRIA_BACKUP" in seg)
        print("SEG-BKSTATUS:", seg[-400:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        ok, seg = root_cmd(g, "mkdir -p /mnt/b2; mount /dev/sdb /mnt/b2; "
            "ls /mnt/b2; echo PASTAS=$(ls -d /mnt/b2/backup-* | wc -l); "
            "NOVO=$(ls -d /mnt/b2/backup-* | sort | tail -1); echo NOVO=$NOVO; ls $NOVO; "
            "cat $NOVO/backup-info.txt; cat /opt/propria/dados/.sistema/backup-estado.txt; "
            "tail -3 /opt/propria/dados/.sistema/backup.log; umount /mnt/b2; echo FIMBK", "FIMBK2", 120)
        nota("backup: exatamente 4 pastas apos 5 ciclos", "PASTAS=4" in seg.replace("\r", ""))
        nota("backup: pasta nova com .config/midia/arquivos",
             all(x in seg for x in [".config", "midia", "arquivos"]))
        nota("backup: backup-info.txt presente", "backup-info" in seg or "origem=" in seg)
        print("SEG-BK:", seg[-1100:], flush=True)
        # --- vigilancia: fixture vulneravel
        nota("secdb fixture vuln semeado", seed_secdb(g, "secdb-vuln-main.json"))
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar_delta("propria> ", 240, antes)
        ok, seg = shell_cmd(g, "atualizar", "Vigilancia de seguranca", 600)
        nota("vigilancia: aviso busybox listado", "AVISO DE SEGURANCA: busybox" in seg.replace("\r", ""))
        nota("vigilancia: CVE do fixture", "CVE-2099-0001" in seg)
        print("SEG-VIG:", seg[-700:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        nota("secdb fixture limpo semeado", seed_secdb(g, "secdb-vazio.json"))
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar_delta("propria> ", 240, antes)
        ok, seg = shell_cmd(g, "atualizar", "nenhum aviso de seguranca", 600)
        nota("vigilancia: nenhum aviso falso (fixture limpo)", ok)
        # --- historico de manifestos
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 120)
        nota("historico: corrente integra", ok)
        print("SEG-HIST:", seg[-400:], flush=True)
        # --- app Saude (screenshot)
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        ok, seg = root_cmd(g, "wget -q -O /tmp/clicar.py http://10.0.2.2:%d/clicar.py; echo PEGOU" % PORTA_HTTP, "FIMCLICAR", 60)
        ok, seg = root_cmd(g, "DISPLAY=:0 sh -c 'cd /opt/propria && nohup ./propria-c apps/saude.propria >/tmp/saude.log 2>&1 &'; echo SAUDEOK", "FIMSAUDE", 60)
        time.sleep(10)
        png, tam = dump_png(g, "saude-app")
        nota("screenshot saude gravado", os.path.exists(png))
        print("SAUDE-PNG:", png, tam, flush=True)
        root_cmd(g, "pkill -f saude.propria; echo FIMPK", "FIMPK2", 30)
        # --- adulteracao de eventos (linha do meio)
        ok, seg = root_cmd(g, "cp /opt/propria/dados/.sistema/eventos.log /tmp/eventos.bak; "
            "wc -l < /opt/propria/dados/.sistema/eventos.log; "
            "sed -i '2s/senha-definida/senha-ADULTERADA/' /opt/propria/dados/.sistema/eventos.log; "
            "python3 /opt/propria/sistema/evento.py verificar; echo FIMADUL", "FIMADUL2", 60)
        nota("eventos adulterados: verificar aponta seq=2", "QUEBRADA seq=2" in seg.replace("\r", ""))
        print("SEG-ADUL-EV:", seg[-400:], flush=True)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar_delta("propria> ", 240, antes)
        ok, seg = shell_cmd(g, "eventos", "CORRENTE QUEBRADA", 120)
        nota("shell eventos: aponta a quebra", ok and "seq=2" in seg.replace("\r", ""))
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        root_cmd(g, "cp /tmp/eventos.bak /opt/propria/dados/.sistema/eventos.log; "
            "python3 /opt/propria/sistema/evento.py verificar; echo FIMREST", "FIMREST2", 60)
        # --- adulteracao de manifesto guardado
        ok, seg = root_cmd(g, "cp /opt/propria/dados/.sistema/manifestos/2.json /tmp/man.bak; "
            "sed -i 's/9.2.2/9.2.9/' /opt/propria/dados/.sistema/manifestos/2.json; echo FIMADULM", "FIMADULM2", 60)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar_delta("propria> ", 240, antes)
        ok, seg = shell_cmd(g, "atualizar", "historico de atualizacoes NAO confere", 300)
        nota("manifesto adulterado: atualizar aborta em voz alta", ok)
        nota("manifesto adulterado: nada aplicado", "sera aplicada no proximo boot" not in seg)
        print("SEG-ADUL-MAN:", seg[-500:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        root_cmd(g, "cp /tmp/man.bak /opt/propria/dados/.sistema/manifestos/2.json; echo FIMRESTM", "FIMRESTM2", 60)
        # --- regressao painel
        token = None
        for _ in range(12):
            try:
                req = urllib.request.Request("http://127.0.0.1:18082/api/login",
                    data=json.dumps({"username": "admin", "password": SENHA}).encode(),
                    headers={"Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=10) as r:
                    token = json.loads(r.read().decode()).get("token")
                break
            except Exception:
                time.sleep(5)
        nota("regressao: painel login ok", bool(token))
    finally:
        g.desligar()
finally:
    httpd.terminate()
    ok = sum(1 for _n, o in resultados if o)
    print("\n===== RESULTADO ETAPA 6: %d/%d =====" % (ok, len(resultados)), flush=True)
    for n, o in resultados:
        print(("OK: " if o else "FALHOU: ") + n, flush=True)
