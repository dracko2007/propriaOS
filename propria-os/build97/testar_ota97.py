# Aceite build97: correcao estrutural da Etapa 6.
# Boot1: 9.1 pristine + senha + repo v5 + cenario VENCIDO semeado
#   (backup-estado.txt com ultima em 2020 - truque de cenario
#   documentado nas NOTAS; nenhum comando de backup e dado).
# Boot2: aplicacao do v5; SEM nenhum comando de backup/eventos, o
#   40-midia (substituido) deve espelhar o ota.log e lancar o laco
#   do backup, que deve fazer o backup automatico sozinho.
# Boot3: nao vencido - laco vivo e unico, espelho sem duplicar,
#   vigia do publicar unico e funcional, regressoes.
import hashlib, json, os, re, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build97"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.1-combinada-teste.img"
IMG = os.path.join(BASE, "teste-ota97.img")
SER = os.path.join(BASE, "ser-ota97.sock")
MON = os.path.join(BASE, "mon-ota97.sock")
PORTA_HTTP = 8897
SHA_PROVA = "0176d3e3706ac591b53fa485e49b9b40e08aff9e66c788645fa303215bd95699"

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
            "-netdev", "user,id=n0,hostfwd=tcp::18097-:8082",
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

def contar_lacos(seg, nome):
    # linhas do segmento vindas de: for p in /proc/.../cmdline
    return seg.count(nome)

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"], cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)
# disco de backup: imagem ext4 NOVA de 512MB rotulo PROPRIA_BACKUP
# criada para este aceite (a de build96 trazia 4 pastas do aceite
# da Etapa 6 e sujaria a contagem de pastas)

try:
    print("=== BOOT 1: 9.1 pristine + atualizar v5 + cenario vencido ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell 9.1 abriu", g.esperar("propria> ", 600))
        g.enviar("sair")
        nota("boot1: root de teste", g.esperar("MODO TESTE", 60))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 180)
        nota("boot1: aplicar-senha", okh and "concluido" in segh)
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/repo\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF")
        nota("boot1: atualizar.conf gravado", ok)
        # Cenario VENCIDO (truque documentado): estado com ultima em
        # 2020 + conf ativa; marcador em midia p/ conferir no backup.
        ok, seg = root_cmd(g,
            "mkdir -p /opt/propria/dados/.sistema /opt/propria/dados/.config /opt/propria/dados/midia; "
            "printf 'intervalo_dias=7\\nativado=sim\\n' > /opt/propria/dados/.config/backup.conf; "
            "printf 'ultima=2020-01-01 00:00:00\\ndestino=\\nproxima=2020-01-08 00:00:00\\nresultado=antigo\\n' > /opt/propria/dados/.sistema/backup-estado.txt; "
            "printf 'MARCADOR-BUILD97\\n' > /opt/propria/dados/midia/marcador97.txt; "
            "cat /opt/propria/dados/.sistema/backup-estado.txt; echo FIMVENC", "FIMVENC2", 60)
        nota("boot1: cenario vencido semeado (ultima=2020)", ok and "2020-01-01" in seg)
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot1: shell reabriu", g.esperar_delta("propria> ", 240, antes))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 600)
        nota("atualizar v5: baixou e avisou", ok)
        nota("atualizar v5: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v5: servicos -> 9.2.2", "servicos: 9.0 -> 9.2.2" in seg)
        print("SEG-ATUALIZAR:", seg[-500:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()

    print("=== BOOT 2: aplicacao v5 - backup e espelho SO pelo boot ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu (boot-ok)", g.esperar("propria> ", 600))
        # NENHUM comando ate os servicos assentarem: o ciclo de
        # backup roda em background a partir do 40-midia.
        time.sleep(120)
        g.enviar("sair"); nota("boot2: root", g.esperar("MODO TESTE", 60))
        nota("boot2: sonda root", sonda_root(g))
        ok, seg = root_cmd(g,
            "for c in servicos shell; do printf '%s=' $c; cat /opt/propria/dados/.sistema/componentes/$c/versao.txt; done; "
            "grep -n 'via 40-midia' /etc/local.d/40-midia.start | head -3; echo FIMCOMP", "FIMCOMP2", 120)
        nota("boot2: servicos 9.2.2 aplicado/sombreado", "servicos=9.2.2" in seg)
        print("SEG-COMP:", seg[-400:], flush=True)
        # PROVA 1+2: laco vivo + estado virado sozinho
        ok, seg = root_cmd(g,
            "for p in /proc/[0-9]*/cmdline; do tr '\\0' ' ' < $p 2>/dev/null; echo; done > /tmp/procs.txt; "
            "echo LACO-BACKUP=$(grep -c 'backup.py ciclo' /tmp/procs.txt); "
            "echo LACO-PUBLICAR=$(grep -c 'publicar.py ciclo' /tmp/procs.txt); "
            "cat /opt/propria/dados/.sistema/backup-estado.txt; "
            "echo ---LOOPLOG; cat /opt/propria/dados/.sistema/backup-loop.log; "
            "echo ---BACKUPLOG; cat /opt/propria/dados/.sistema/backup.log; echo FIMLACO", "FIMLACO2", 120)
        print("SEG-LACO:", seg[-1200:], flush=True)
        m = re.search(r"LACO-BACKUP=(\d+)", seg)
        nota("P1: laco do backup VIVO no boot (processo presente)", bool(m) and int(m.group(1)) >= 1)
        nota("P2: estado virou resultado=ok SEM comando", "resultado=ok" in seg)
        nota("P2: estado NAO tem mais ultima=2020", "ultima=2020" not in seg)
        nota("P2: backup.log registra o ciclo automatico (backup: ok)", "backup: ok" in seg)
        globals()["LACO_BACKUP_B2"] = int(m.group(1)) if m else -1
        m2 = re.search(r"LACO-PUBLICAR=(\d+)", seg)
        globals()["LACO_PUB_B2"] = int(m2.group(1)) if m2 else -1
        # PROVA 2 (conteudo): inspecao posterior do disco PROPRIA_BACKUP
        ok, seg = root_cmd(g,
            "DEV=$(blkid | grep 'PROPRIA_BACKUP' | cut -d: -f1); echo DEV=$DEV; "
            "mkdir -p /mnt/inspec; mount $DEV /mnt/inspec; "
            "ls /mnt/inspec/; D=$(ls -d /mnt/inspec/backup-* | head -1); echo PASTA=$D; "
            "ls $D; cat $D/backup-info.txt; cat $D/midia/marcador97.txt; "
            "ls $D/.config/atualizar.conf; umount /mnt/inspec; echo FIMDISCO", "FIMDISCO2", 180)
        print("SEG-DISCO:", seg[-900:], flush=True)
        nota("P2: pasta backup-<data> criada no PROPRIA_BACKUP", "backup-20" in seg)
        nota("P2: backup contem midia/marcador97.txt", "MARCADOR-BUILD97" in seg)
        nota("P2: backup contem .config (atualizar.conf) + backup-info.txt",
             "atualizar.conf" in seg and "backup-info.txt" in seg and "origem=/opt/propria/dados" in seg)
        # PROVA 3: espelho no boot
        ok, seg = root_cmd(g,
            "cat /opt/propria/dados/.sistema/eventos.log; "
            "python3 /opt/propria/sistema/evento.py verificar; echo FIMEVENTOS", "FIMEVENTOS2", 120)
        print("SEG-EVENTOS:", seg[-1200:], flush=True)
        nota("P3: eventos.log ganhou 'atualizacao-aplicada' do v5 NESTE boot",
             "atualizacao-aplicada:" in seg and "servicos 9.2.2" in seg)
        nota("P3: eventos.log ganhou o evento do ciclo de backup (backup-ok)", "backup-ok" in seg)
        nota("P3: corrente INTEGRA apos o boot", "INTEGRA" in seg)
        globals()["NEVENTOS_B2"] = seg.count("atualizacao-aplicada:")
        # shell: regressoes + historico (ancora v5) + eventos
        antes = len(g.texto())
        g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
        nota("boot2: shell reabriu", g.esperar_delta("propria> ", 240, antes))
        ok, seg = shell_cmd(g, "versao", "Ambiente: Propria UX", 60)
        nota("regressao: versao", ok)
        ok, seg = shell_cmd(g, "ajuda", "backup agora", 60)
        nota("regressao: ajuda", ok)
        ok, seg = shell_cmd(g, "discos", "Saude dos discos", 120)
        nota("regressao: discos", ok)
        ok, seg = shell_cmd(g, "eventos", "corrente integra", 120)
        nota("regressao/P3: shell 'eventos' corrente integra", ok)
        ok, seg = shell_cmd(g, "atualizar", "nenhum componente novo", 600)
        nota("boot2: atualizar ancora a corrente local no v5",
             ok and "ancora o historico local" in seg)
        ok, seg = shell_cmd(g, "atualizar historico", "corrente integra (OK)", 120)
        nota("regressao: atualizar historico integro com v5", ok and "manifesto 5" in seg)
        print("SEG-HIST:", seg[-300:], flush=True)
        ok, seg = shell_cmd(g, "backup", "resultado=ok", 120)
        nota("regressao/P2: shell 'backup' (status) mostra resultado=ok", ok)
        g.enviar("sair"); g.esperar("MODO TESTE", 60); sonda_root(g)
        ok, seg = root_cmd(g,
            "wget -q -O- --post-data='{\"username\":\"admin\",\"password\":\"propria123\"}' --header='Content-Type: application/json' http://127.0.0.1:8082/api/login | head -c 40; echo; echo FIMJWT", "FIMJWT2", 120)
        nota("regressao: painel login devolve JWT", ok and "eyJ" in seg)
    finally:
        g.desligar()

    print("=== BOOT 3: unicidade, espelho idempotente, publicar vivo ===", flush=True)
    g = Guest()
    try:
        nota("boot3: shell abriu", g.esperar("propria> ", 600))
        time.sleep(90)
        g.enviar("sair"); nota("boot3: root", g.esperar("MODO TESTE", 60))
        nota("boot3: sonda root", sonda_root(g))
        ok, seg = root_cmd(g,
            "for p in /proc/[0-9]*/cmdline; do tr '\\0' ' ' < $p 2>/dev/null; echo; done > /tmp/procs.txt; "
            "echo LACO-BACKUP=$(grep -c 'backup.py ciclo' /tmp/procs.txt); "
            "echo LACO-PUBLICAR=$(grep -c 'publicar.py ciclo' /tmp/procs.txt); "
            "tail -2 /opt/propria/dados/.sistema/backup-loop.log; "
            "grep -c 'atualizacao-aplicada:' /opt/propria/dados/.sistema/eventos.log; "
            "python3 /opt/propria/sistema/evento.py verificar; echo FIMUNI", "FIMUNI2", 120)
        print("SEG-UNI:", seg[-900:], flush=True)
        mb = re.search(r"LACO-BACKUP=(\d+)", seg)
        mp = re.search(r"LACO-PUBLICAR=(\d+)", seg)
        # cada laco = 1 shell do while + (python transitorio ou nao);
        # a unicidade e medida pelos shells de laco: contamos as
        # linhas com 'while true' no dump bruto abaixo.
        ok2, seg2 = root_cmd(g,
            "grep 'while true' /tmp/procs.txt | grep -c 'backup.py ciclo'; "
            "grep 'while true' /tmp/procs.txt | grep -c 'publicar.py ciclo'; echo FIMWHILE", "FIMWHILE2", 60)
        print("SEG-WHILE:", seg2[-300:], flush=True)
        nums = re.findall(r"\n(\d+)\n", seg2)
        nota("P4: exatamente UM laco-shell de backup", len(nums) >= 1 and nums[0] == "1")
        nota("P4: exatamente UM laco-shell do vigia publicar", len(nums) >= 2 and nums[1] == "1")
        nota("P4/P1: boot3 laco do backup rodou e NAO repetiu (ainda nao vencido)",
             "ainda nao vencido" in seg)
        mcnt = re.search(r"\n(\d+)\nINTEGRA", seg)
        nota("P4/P3: espelho idempotente - 'atualizacao-aplicada' continua 1 so",
             bool(mcnt) and mcnt.group(1) == "1")
        nota("P3: corrente segue INTEGRA no boot3", "INTEGRA" in seg)
        # disco: numero de pastas nao cresceu
        ok, seg = root_cmd(g,
            "DEV=$(blkid | grep 'PROPRIA_BACKUP' | cut -d: -f1); mkdir -p /mnt/inspec; mount $DEV /mnt/inspec; "
            "ls -d /mnt/inspec/backup-* | wc -l; ls /mnt/inspec/; umount /mnt/inspec; echo FIMDISCO3", "FIMDISCO32", 120)
        print("SEG-DISCO3:", seg[-300:], flush=True)
        nota("P4: boot3 NAO criou pasta nova de backup (contagem=1)",
             re.search(r"\n1\n", seg) is not None)
        # publicar continua funcionando (Etapa 7 de pe)
        ok, seg = root_cmd(g,
            "wget -q -O /opt/propria/dados/publicar/prova97.txt http://10.0.2.2:%d/fixture/prova97.txt; "
            "sha256sum /opt/propria/dados/publicar/prova97.txt; echo FIMDROP" % PORTA_HTTP, "FIMDROP2", 120)
        nota("P4: drop prova97.txt em publicar/", ok and SHA_PROVA in seg)
        okp = False; segp = ""
        ini = time.time()
        while time.time() - ini < 300 and not okp:
            okp2, segp = root_cmd(g,
                "grep -c prova97.txt /opt/propria/dados/midia/lista.json 2>/dev/null; echo FIMESP", "FIMESP2", 60)
            if okp2 and re.search(r"\n1\n", segp): okp = True
            else: time.sleep(10)
        nota("P4: vigia da Etapa 7 publicou prova97.txt sozinho", okp)
        ok, seg = root_cmd(g,
            "sha256sum /opt/propria/dados/midia/prova97.txt; "
            "python3 /opt/propria/sistema/evento.py verificar; echo FIMFIM", "FIMFIM2", 120)
        nota("P4: copia em midia identica + corrente integra ao fim",
             SHA_PROVA in seg and "INTEGRA" in seg)
    finally:
        g.desligar()
finally:
    httpd.terminate()
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO: %d/%d ===" % (ok, len(resultados)), flush=True)
    with open(os.path.join(BASE, "logs", "aceite97.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO: %d/%d ===\n" % (ok, len(resultados)))
