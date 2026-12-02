import hashlib, json, os, re, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build96"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.1-combinada-teste.img"
IMG = os.path.join(BASE, "teste-ota96.img")
SER = os.path.join(BASE, "ser-ota96.sock")
MON = os.path.join(BASE, "mon-ota96.sock")
PORTA_HTTP = 8896
SENHA = "propria123"
SHA_TESTE1 = "e7a205d21a751fe5ffed2f6a90299c07a4f7715a6b6d67feef19a33d51447131"
SHA_FOTO2 = "b1ff9c8ea3a780bad09b346c423d2d0e46815926879b18e841d928376a946640"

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
            "-hda", IMG, "-hdb", os.path.join(BASE, "backup-disco.img"),
            "-boot", "order=c", "-display", "none",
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
    return ok, g.texto()[antes:].replace("\r\n", "\n")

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
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def esperar_publicacao(g, nome, timeout=420):
    """Sonda (como root) ate lista.json conter o nome e o estado
    registrar o arquivo; devolve o segmento da ultima sonda."""
    ini = time.time()
    seg = ""
    while time.time() - ini < timeout:
        ok, seg = root_cmd(
            g, "grep -c %s /opt/propria/dados/midia/lista.json 2>/dev/null; "
               "tail -3 /opt/propria/dados/.sistema/publicar.log 2>/dev/null" % nome,
            "FIMESP", 60)
        if ok and re.search(r"\n1\n", seg):
            return True, seg
        time.sleep(10)
    return False, seg

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)

modos_antes = {}
try:
    print("=== BOOT 1: 9.1 pristine + atualizar (build96, manifesto v4) ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell 9.1 abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("boot1: root de teste", g.esperar("MODO TESTE", 60))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 180)
        nota("boot1: aplicar-senha", okh and "concluido" in segh)
        ok, seg = root_cmd(g, "stat -c '%a' /opt/propria/dados/midia; ls -la /opt/propria/dados/ | head -20; echo FIMPERM", "FIMPERM2", 60)
        m = re.search(r"\n(\d{3,4})\n", seg)
        if m: modos_antes["midia"] = m.group(1)
        print("SEG-PERM-ANTES:", seg[-400:], flush=True)
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/repo\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF")
        nota("boot1: atualizar.conf gravado", ok)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot1: shell reabriu", g.esperar_delta("propria> ", 240, antes))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 600)
        nota("atualizar: baixou e avisou", ok)
        nota("atualizar: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar: servicos 9.0 -> 9.2.1", "servicos: 9.0 -> 9.2.1" in seg)
        nota("atualizar: shell 9.1 -> 9.3.0", "shell: 9.1 -> 9.3.0" in seg)
        print("SEG-ATUALIZAR:", seg[-600:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()

    print("=== BOOT 2: aplicacao + fluxo publicar ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu", g.esperar("propria> ", 600))
        ok, seg = shell_cmd(g, "versao", "Ambiente: Propria UX", 60)
        nota("versao ok", ok)
        ok, seg = shell_cmd(g, "ajuda", "publicar verificar", 60)
        nota("ajuda: publicar + verificar", ok and "publicar" in seg)
        ok, seg = shell_cmd(g, "publicar", "publicados:", 120)
        nota("shell publicar (status, 0 publicados)", ok and "publicados: 0" in seg)
        ok, seg = shell_cmd(g, "atualizar", "nenhum componente novo", 600)
        nota("boot2 atualizar (shell novo): ancora a corrente no v4",
             ok and "ancora o historico local" in seg)
        print("SEG-ANCORA:", seg[-400:], flush=True)
        g.enviar("sair"); nota("boot2: root", g.esperar("MODO TESTE", 60))
        nota("boot2: sonda root", sonda_root(g))
        ok, seg = root_cmd(g, "for c in servicos shell; do printf '%s=' $c; cat /opt/propria/dados/.sistema/componentes/$c/versao.txt; done; "
            "ls /opt/propria/sistema/publicar.py /etc/local.d/97-publicar.start; "
            "grep -c 'LocalHostAuth=false' /opt/propria/dados/.qbit-profile/qBittorrent/config/qBittorrent.conf; "
            "ls -d /opt/propria/dados/publicar; echo FIMCOMP", "FIMCOMP2", 120)
        nota("componentes servicos 9.2.1 / shell 9.3.0", "servicos=9.2.1" in seg and "shell=9.3.0" in seg)
        nota("publicar.py + starter 97 presentes", "publicar.py" in seg and "97-publicar" in seg)
        nota("qbit conf: LocalHostAuth=false presente", re.search(r"\n1\n", seg) is not None)
        nota("pasta dados/publicar criada pelo starter", "/opt/propria/dados/publicar" in seg)
        print("SEG-COMP:", seg[-500:], flush=True)
        # API do qBittorrent SEM login (sessao local 127.0.0.1)
        ok, seg = root_cmd(g, "python3 -c \"import urllib.request; print('QBITVER', urllib.request.urlopen('http://127.0.0.1:8080/api/v2/app/version', timeout=20).read().decode())\"", "FIMQBIT", 120)
        nota("qbit API local sem senha responde (versao)", ok and "QBITVER" in seg)
        print("SEG-QBIT:", seg[-300:], flush=True)
        # --- publica teste1.bin ---
        ok, seg = root_cmd(g, "wget -q -O /opt/propria/dados/publicar/teste1.bin http://10.0.2.2:%d/fixture/teste1.bin; sha256sum /opt/propria/dados/publicar/teste1.bin; echo FIMDROP" % PORTA_HTTP, "FIMDROP2", 180)
        nota("drop teste1.bin em publicar/ (sha confere)", ok and SHA_TESTE1 in seg)
        okp, segp = esperar_publicacao(g, "teste1.bin")
        nota("vigia publicou teste1.bin (lista.json)", okp)
        print("SEG-ESP:", segp[-400:], flush=True)
        ok, seg = root_cmd(g, "sha256sum /opt/propria/dados/midia/teste1.bin; stat -c '%a' /opt/propria/dados/midia/teste1.bin; "
            "cat /opt/propria/dados/midia/lista.json; echo FIMLISTA", "FIMLISTA2", 120)
        nota("copia em midia identica (sha256)", SHA_TESTE1 in seg)
        nota("copia em midia modo 644", re.search(r"\n644\n", seg) is not None)
        seg_lista1 = seg
        mr = re.search(r'"merkle_raiz":\s*"([0-9a-f]{64})"', seg)
        if mr:
            with open(os.path.join(BASE, "logs", "raiz1.txt"), "w") as f:
                f.write(mr.group(1))
        m = re.search(r'"infohash":\s*"([0-9a-f]{40})"', seg)
        infohash1 = m.group(1) if m else ""
        nota("lista.json: entrada teste1 com sha+infohash", SHA_TESTE1 in seg and bool(infohash1))
        print("INFOHASH1:", infohash1, flush=True)
        ok, seg = root_cmd(g, "python3 -c \"import urllib.request,json; d=json.loads(urllib.request.urlopen('http://127.0.0.1:8080/api/v2/torrents/info?hashes=%s', timeout=20).read()); print('TORR', d[0]['hash'], d[0]['state'], d[0]['progress'])\"" % infohash1, "FIMTORR", 120)
        nota("qbit: torrent presente com o infohash da lista", ok and bool(infohash1) and infohash1 in seg)
        nota("qbit: estado semeando (uploading/stalledUP/queuedUP/forcedUP)",
             any(s in seg for s in ("uploading", "stalledUP", "queuedUP", "forcedUP")))
        nota("qbit: progress 1 (conferido, nao baixando)", " 1" in seg or " 1.0" in seg)
        print("SEG-TORR:", seg[-300:], flush=True)
        # HTTPS da midia + painel
        ok, seg = root_cmd(g, "wget -q --no-check-certificate -O /tmp/get.bin https://127.0.0.1:8443/teste1.bin; sha256sum /tmp/get.bin; "
            "ls /opt/propria/dados/arquivos/midia/; echo FIMHTTPS", "FIMHTTPS2", 180)
        nota("GET HTTPS 8443 da midia identico", ok and SHA_TESTE1 in seg)
        nota("painel: arquivos/midia lista o publicado", "teste1.bin" in seg)
        ok, seg = root_cmd(g, "wget -q -O- --post-data='{\"username\":\"admin\",\"password\":\"propria123\"}' --header='Content-Type: application/json' http://127.0.0.1:8082/api/login | head -c 40; echo; echo FIMJWT", "FIMJWT2", 120)
        nota("painel: login devolve JWT", ok and "eyJ" in seg)
        print("SEG-JWT:", seg[-200:], flush=True)
        # shell: status + verificar integro
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot2: shell reabriu", g.esperar_delta("propria> ", 240, antes))
        ok, seg = shell_cmd(g, "publicar", "publicados: 1", 120)
        nota("shell publicar: 1 publicado", ok)
        nota("shell publicar: raiz curta + assinatura valida", "merkle raiz:" in seg and "assinatura: valida" in seg)
        ok, seg = shell_cmd(g, "publicar verificar", "raiz confere", 180)
        nota("shell publicar verificar: integra (raiz+assinatura)", ok)
        print("SEG-VERIF:", seg[-400:], flush=True)
        # --- adulteracao ---
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        ok, seg = root_cmd(g, "printf 'X' | dd of=/opt/propria/dados/midia/teste1.bin bs=1 seek=1000 conv=notrunc 2>/dev/null; sha256sum /opt/propria/dados/midia/teste1.bin; echo FIMADULT", "FIMADULT2", 60)
        nota("byte adulterado (sha mudou)", ok and SHA_TESTE1 not in seg.split("sha256sum")[-1])
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar_delta("propria> ", 240, antes)
        ok, seg = shell_cmd(g, "publicar verificar", "ADULTERADO", 180)
        nota("verificar ACUSA teste1.bin pelo nome", ok and "teste1.bin" in seg)
        print("SEG-ADULT:", seg[-400:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        ok, seg = root_cmd(g, "cp /opt/propria/dados/publicar/teste1.bin /opt/propria/dados/midia/teste1.bin; chmod 644 /opt/propria/dados/midia/teste1.bin; sha256sum /opt/propria/dados/midia/teste1.bin; echo FIMREST", "FIMREST2", 60)
        nota("byte restaurado (copia do original intacto)", ok and SHA_TESTE1 in seg)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar_delta("propria> ", 240, antes)
        ok, seg = shell_cmd(g, "publicar verificar", "raiz confere", 180)
        nota("verificar volta a integra apos restaurar", ok)
        # --- segundo arquivo ---
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        ok, seg = root_cmd(g, "wget -q -O /opt/propria/dados/publicar/foto2.png http://10.0.2.2:%d/fixture/foto2.png; sha256sum /opt/propria/dados/publicar/foto2.png; echo FIMDROP2" % PORTA_HTTP, "FIMDROP22", 120)
        nota("drop foto2.png (sha confere)", ok and SHA_FOTO2 in seg)
        okp, segp = esperar_publicacao(g, "foto2.png")
        nota("vigia publicou foto2.png", okp)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/midia/lista.json; echo FIMLISTA2", "FIMLISTA22", 120)
        seg_lista2 = seg
        nota("lista.json: 2 entradas (teste1+foto2)", "teste1.bin" in seg and "foto2.png" in seg and SHA_FOTO2 in seg)
        # salva lista.json + pub p/ conferencia NO HOST
        ini = seg.find("{")
        fim = seg.rfind("}")
        try:
            doc = json.loads(seg[ini:fim + 1])
            with open(os.path.join(BASE, "logs", "lista-guest.json"), "w") as f:
                json.dump(doc, f)
            nota("lista.json do guest capturada p/ host", True)
            globals()["DOC_LISTA"] = doc
        except Exception as e:
            nota("lista.json do guest capturada p/ host (%r)" % e, False)
        ok, seg = root_cmd(g, "cat /opt/propria/dados/midia/lista.json.pub; echo FIMPUB", "FIMPUB2", 60)
        ini = seg.find("-----BEGIN")
        fim = seg.find("-----END PUBLIC KEY-----")
        if ini >= 0 and fim > ini:
            pub = seg[ini:fim + len("-----END PUBLIC KEY-----")] + "\n"
            with open(os.path.join(BASE, "logs", "lista-guest.pub"), "w") as f:
                f.write(pub)
            nota("lista.json.pub capturada p/ host", True)
        else:
            nota("lista.json.pub capturada p/ host", False)
        # verificacao independente DENTRO do guest (script do host)
        ok, seg = root_cmd(g, "wget -q -O /tmp/verificar_independente.py http://10.0.2.2:%d/fixture/verificar_independente.py; python3 /tmp/verificar_independente.py /opt/propria/dados/midia; echo FIMVIG" % PORTA_HTTP, "FIMVIG2", 180)
        nota("guest: verificacao independente INTEGRA (merkle+openssl)", ok and "VEREDITO: INTEGRA" in seg)
        print("SEG-VIG:", seg[-400:], flush=True)
        # eventos + historico + permissoes depois + regressoes
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        g.esperar_delta("propria> ", 240, antes)
        ok, seg = shell_cmd(g, "eventos", "corrente integra", 120)
        nota("eventos: corrente integra", ok)
        nota("eventos: ha evento de publicacao", "publicado:" in seg or "publicacao" in seg)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 120)
        nota("atualizar historico: corrente integra com v4", ok and "manifesto 4" in seg)
        ok, seg = shell_cmd(g, "publicar", "publicados: 2", 120)
        nota("shell publicar: 2 publicados", ok)
        ok, seg = shell_cmd(g, "backup", "Backup automatico", 120)
        nota("regressao: backup status", ok)
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        ok, seg = root_cmd(g, "python3 /opt/propria/sistema/evento.py verificar; grep -c 'publicado:' /opt/propria/dados/.sistema/eventos.log; "
            "stat -c '%a' /opt/propria/dados/midia; ls -la /opt/propria/dados/midia/; echo FIMREG", "FIMREG2", 120)
        nota("evento.py verificar: INTEGRA", "INTEGRA" in seg)
        m = re.search(r"\n(\d{3,4})\n", seg)
        nota("midia: modo da pasta INALTERADO (%s)" % modos_antes.get("midia"),
             bool(m) and m.group(1) == modos_antes.get("midia"))
        print("SEG-REG:", seg[-600:], flush=True)
    finally:
        g.desligar()
finally:
    httpd.terminate()
    # conferencia NO HOST da lista capturada (merkle + assinatura)
    try:
        doc = globals().get("DOC_LISTA")
        pub = open(os.path.join(BASE, "logs", "lista-guest.pub")).read()
        d = os.path.join(BASE, "logs", "hostcheck")
        os.makedirs(d, exist_ok=True)
        shutil.copy(os.path.join(BASE, "fixture", "teste1.bin"), os.path.join(d, "teste1.bin"))
        shutil.copy(os.path.join(BASE, "fixture", "foto2.png"), os.path.join(d, "foto2.png"))
        with open(os.path.join(d, "lista.json"), "w") as f:
            json.dump(doc, f)
        with open(os.path.join(d, "lista.json.pub"), "w") as f:
            f.write(pub)
        r = subprocess.run(["python3", os.path.join(BASE, "hosttest", "verificar_independente.py"), d],
                           capture_output=True, text=True, timeout=120)
        print(r.stdout, flush=True)
        nota("HOST: merkle 2 folhas + assinatura conferem fora do guest",
             "VEREDITO: INTEGRA" in r.stdout)
        raiz1 = open(os.path.join(BASE, "logs", "raiz1.txt")).read().strip()
        print("raiz com 1 arquivo:", raiz1, flush=True)
        print("raiz com 2 arquivos:", doc["merkle_raiz"], flush=True)
        nota("HOST: raiz mudou com o 2o arquivo",
             raiz1 != doc["merkle_raiz"] and raiz1 == SHA_TESTE1)
    except Exception as e:
        nota("HOST: conferencia externa (%r)" % e, False)
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO: %d/%d ===" % (ok, len(resultados)), flush=True)
    with open(os.path.join(BASE, "logs", "aceite96.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO: %d/%d ===\n" % (ok, len(resultados)))
