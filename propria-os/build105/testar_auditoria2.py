# Aceite build105 (v2, enxuto): acesso de auditoria da Muse.
# A entrega e para a IMAGEM 9.1.2 (OTA congelado pelo usuario),
# entao a prova instala SO o delta (5 arquivos, 15 KB) nos
# caminhos reais de um sistema 9.1 instalado - exatamente onde a
# imagem 9.1.2 vai carrega-los - e exercita tudo:
# Boot1: delta aplicado a mao + 'auditoria.sh aplicar' (o que o
#   starter faz) -> provas funcionais completas (estado, ligar,
#   SSH por chave/recusas, eventos+vigia, RDP, muse-teste,
#   desligar).
# Boot2: o starter (10-firewall.start novo) reaplica SOZINHO o
#   estado DESLIGADO no boot; liga de novo e desliga a VM.
# Boot3: o starter reaplica o LIGADO: portao aberto, chave
#   presente, SSH entra sem religar.
import os, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build105"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.1-combinada-teste.img"
IMG = os.path.join(BASE, "teste2.img")
SER = os.path.join(BASE, "ser-105.sock")
MON = os.path.join(BASE, "mon-105.sock")
PORTA_HTTP = 8905
PORTA_SSH = 10022
PORTA_RDP = 13389
CHAVE_VM = os.path.expanduser("~/.ssh/id_ed25519")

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
            "-netdev", f"user,id=n0,hostfwd=tcp::{PORTA_SSH}-:22,hostfwd=tcp::{PORTA_RDP}-:3389",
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
        threading.Thread(target=self._enter_isolinux, daemon=True).start()
    def _enter_isolinux(self):
        # Nesta caixa o timeout do ISOLINUX nao dispara sozinho:
        # Enter periodico nos primeiros minutos destrava o boot
        # (depois do kernel subir, Enter no prompt e inofensivo).
        fim = time.time() + 150
        while self.vivo and time.time() < fim:
            try:
                m = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                m.connect(MON); m.settimeout(2)
                try: m.recv(4096)
                except (socket.timeout, TimeoutError): pass
                m.sendall(b"sendkey ret\n"); time.sleep(1); m.close()
            except OSError: pass
            time.sleep(20)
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
    def enviar(self, s):
        try: self.sock.sendall((s + "\n").encode())
        except OSError: pass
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

def root_cmd(g, cmd, marcador, timeout=180):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def shell_cmd(g, cmd, trecho, timeout=240):
    antes = len(g.texto())
    g.enviar(cmd)
    ok = g.esperar_delta(trecho, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def abrir_shell(g, timeout=300):
    antes = len(g.texto())
    g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
    return g.esperar_delta("propria> ", timeout, antes)

def ssh_host(args, timeout=40):
    # O ultimo elemento de args e o comando remoto: ele vai DEPOIS
    # do destino (a ordem anterior fazia o ssh tratar o comando
    # como hostname — bug corrigido em 2026-12-01).
    comando = args[-1]
    cmd = ["ssh", "-p", str(PORTA_SSH), "-o", "StrictHostKeyChecking=no",
           "-o", "UserKnownHostsFile=/dev/null", "-o", "BatchMode=yes",
           "-o", "ConnectTimeout=15"] + args[:-1] + ["muse@127.0.0.1",
                                                     comando]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "timeout"

def ssh_chave_vm(comando):
    return ssh_host(["-o", "IdentitiesOnly=yes", "-i", CHAVE_VM, comando])

httpd = subprocess.Popen(["python3", "-m", "http.server", str(PORTA_HTTP),
                          "--bind", "0.0.0.0"],
                         cwd=BASE,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
if os.path.exists(IMG): os.remove(IMG)
shutil.copyfile(ORIG, IMG)

try:
    print("=== BOOT 1: delta + provas funcionais ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell 9.1 abriu", g.esperar("propria> ", 5400))
        g.enviar("sair")
        nota("boot1: root de teste", g.esperar("MODO TESTE", 120))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 300)
        nota("boot1: aplicar-senha da fixture", okh and "concluido" in segh)
        ok, seg = root_cmd(g,
            "wget -q -O /tmp/delta.tar.gz http://10.0.2.2:%d/delta.tar.gz && "
            "tar -xzf /tmp/delta.tar.gz -C / && "
            "ls /opt/propria/sistema/auditoria.sh /opt/propria/sistema/auditoria-logins.sh "
            "/opt/propria/sistema/muse-auditoria.pub && "
            "sh -n /opt/propria/sistema/auditoria.sh && sh -n /opt/propria/sistema/auditoria-logins.sh && "
            "grep -c auditoria /etc/local.d/10-firewall.start; echo FIMDELTA" % PORTA_HTTP,
            "FIMDELTA2", 300)
        nota("boot1: delta instalado nos caminhos reais (5 arquivos)", ok and "auditoria.sh" in seg)
        print("SEG-DELTA:", seg[-400:], flush=True)
        ok, seg = root_cmd(g,
            "/bin/sh /opt/propria/sistema/auditoria.sh aplicar; "
            "nft list table inet auditoria >/dev/null 2>&1 && echo PORTAO-FECHADO || echo PORTAO-ABERTO; "
            "echo FIMAPL", "FIMAPL2", 180)
        nota("boot1: 'auditoria.sh aplicar' fecha o portao (padrao desligado)",
             ok and "PORTAO-FECHADO" in seg)
        nota("boot1: shell novo (9.5.3) abriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "ajuda", "auditoria ligar - libera o acesso da Muse", 120)
        nota("ajuda: lista o comando auditoria", ok)
        rc, out = ssh_chave_vm("whoami")
        nota("ssh muse ANTES de ligar: recusado (conta nao existe)", rc != 0)
        ok, seg = shell_cmd(g, "auditoria", "DESLIGADA (padrao)", 180)
        nota("auditoria estado: DESLIGADA (padrao)", ok)
        nota("auditoria estado: sugere o usuario de teste muse-teste", "muse-teste" in seg)
        print("SEG-ESTADO0:", seg[-800:], flush=True)
        ok, seg = shell_cmd(g, "auditoria ligar", "Auditoria LIGADA nesta maquina", 300)
        nota("auditoria ligar: ligou", ok)
        nota("auditoria ligar: Tailscale aguardando o login do dono",
             "Falta so o Tailscale" in seg)
        print("SEG-LIGAR:", seg[-800:], flush=True)
        ok, seg = shell_cmd(g, "eventos", "auditoria ligada", 120)
        nota("eventos: 'auditoria ligada' registrado na corrente", ok)
        g.enviar("sair"); g.esperar("MODO TESTE", 120)
        ok, seg = root_cmd(g,
            "id muse; grep '^muse:' /etc/shadow | cut -c1-12; "
            "ls -la /opt/propria/dados/.config/muse/.ssh/; "
            "nft list table inet auditoria >/dev/null 2>&1 && echo PORTAO-FECHADO || echo PORTAO-ABERTO; "
            "echo FIMPOS", "FIMPOS2", 180)
        nota("pos-ligar: usuario muse existe", ok and "uid=" in seg)
        nota("pos-ligar: shadow do muse sem senha ('*')", "muse:*" in seg)
        nota("pos-ligar: authorized_keys instalado", "authorized_keys" in seg)
        nota("pos-ligar: portao ABERTO (tabela auditoria removida)", "PORTAO-ABERTO" in seg)
        print("SEG-POS:", seg[-700:], flush=True)
        rc, out = ssh_chave_vm("whoami")
        nota("ssh muse com a chave da VM: ENTRA (whoami=muse)", rc == 0 and "muse" in out)
        rc, out = ssh_chave_vm("ls /opt/propria/dados; tail -2 /opt/propria/dados/.sistema/ota.log")
        nota("ssh muse: le o disco de dados e os logs", rc == 0 and "midia" in out)
        print("SEG-SSH:", out[-300:], flush=True)
        subprocess.run(["ssh-keygen", "-t", "ed25519", "-N", "", "-f", "/tmp/b105-errada"],
                       capture_output=True)
        rc, out = ssh_host(["-o", "IdentitiesOnly=yes", "-i", "/tmp/b105-errada", "whoami"])
        nota("ssh muse com chave ERRADA: recusado", rc != 0)
        rc, out = ssh_host(["-o", "PreferredAuthentications=password",
                            "-o", "PubkeyAuthentication=no", "whoami"])
        nota("ssh muse por SENHA: recusado (conta sem senha)", rc != 0)
        time.sleep(15)
        ok, seg = root_cmd(g, "python3 /opt/propria/sistema/evento.py ultimos 6; echo FIMEV", "FIMEV2", 180)
        nota("eventos: vigia registrou 'login ssh: muse'", ok and "login ssh: muse" in seg)
        print("SEG-EVENTOS:", seg[-600:], flush=True)
        ok, seg = root_cmd(g, "grep -i 'auth succeeded' /var/log/messages /var/log/auth.log 2>/dev/null | tail -3; echo FIMLOG", "FIMLOG2", 120)
        print("SEG-DROPBEAR-LOG:", seg[-400:], flush=True)
        ok, seg = root_cmd(g, "netstat -ltn 2>/dev/null | grep 3389; echo FIMRDP", "FIMRDP2", 120)
        nota("rdp: xrdp ouvindo na 3389 (edicao Server)", ok and "3389" in seg)
        try:
            s = socket.create_connection(("127.0.0.1", PORTA_RDP), timeout=15)
            s.close()
            nota("rdp: conexao TCP de fora responde (caminho do Terminal)", True)
        except OSError:
            nota("rdp: conexao TCP de fora responde (caminho do Terminal)", False)
        nota("boot1: shell reabriu p/ usuarios", abrir_shell(g))
        antes = len(g.texto())
        g.enviar("usuarios adicionar muse-teste")
        g.esperar_delta("Nova senha para 'muse-teste'", 180, antes)
        g.enviar("teste1234")
        g.esperar_delta("Repita a senha", 120, antes)
        g.enviar("teste1234")
        time.sleep(20)
        ok, seg = shell_cmd(g, "auditoria", "muse-teste (pronto)", 240)
        nota("auditoria estado: usuario de teste muse-teste reconhecido", ok)
        ok, seg = shell_cmd(g, "auditoria desligar", "Auditoria DESLIGADA", 240)
        nota("auditoria desligar: desligou", ok)
        rc, out = ssh_chave_vm("whoami")
        nota("ssh muse APOS desligar: recusado (chave removida)", rc != 0)
        g.enviar("sair"); g.esperar("MODO TESTE", 120)
        ok, seg = root_cmd(g,
            "nft list chain inet auditoria input | grep -o 'dport { 22, 3389 } drop'; "
            "ls /opt/propria/dados/.config/muse/.ssh/ 2>/dev/null; "
            "python3 /opt/propria/sistema/evento.py ultimos 8; echo FIMDES", "FIMDES2", 180)
        nota("pos-desligar: portao FECHADO (regra drop 22/3389 na tailscale0)",
             ok and "dport { 22, 3389 } drop" in seg)
        nota("pos-desligar: evento 'auditoria desligada' na corrente",
             "auditoria desligada" in seg)
        print("SEG-DESLIGAR:", seg[-700:], flush=True)
    finally:
        g.desligar()
    nota("boot1: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 2: starter reaplica o DESLIGADO sozinho ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu", g.esperar("propria> ", 5400))
        g.enviar("sair"); g.esperar("MODO TESTE", 120)
        ok, seg = root_cmd(g,
            "nft list table inet auditoria >/dev/null 2>&1 && echo PORTAO-FECHADO || echo PORTAO-ABERTO; "
            "test -f /opt/propria/dados/.config/muse/.ssh/authorized_keys && echo CHAVE-SIM || echo CHAVE-NAO; "
            "echo FIMP2", "FIMP22", 180)
        nota("boot2: desligado persistiu (starter fechou o portao, sem chave)",
             ok and "PORTAO-FECHADO" in seg and "CHAVE-NAO" in seg)
        nota("boot2: shell reabriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "auditoria ligar", "Auditoria LIGADA nesta maquina", 300)
        nota("boot2: ligou de novo (p/ o boot 3)", ok)
        g.enviar("sair"); g.esperar("MODO TESTE", 120)
    finally:
        g.desligar()
    nota("boot2: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 3: starter reaplica o LIGADO sozinho ===", flush=True)
    g = Guest()
    try:
        nota("boot3: shell abriu", g.esperar("propria> ", 5400))
        g.enviar("sair"); g.esperar("MODO TESTE", 120)
        ok, seg = root_cmd(g,
            "nft list table inet auditoria >/dev/null 2>&1 && echo PORTAO-FECHADO || echo PORTAO-ABERTO; "
            "test -f /opt/propria/dados/.config/muse/.ssh/authorized_keys && echo CHAVE-SIM || echo CHAVE-NAO; "
            "id muse >/dev/null 2>&1 && echo MUSE-SIM || echo MUSE-NAO; "
            "echo FIMP3", "FIMP32", 180)
        nota("boot3: ligado persistiu (portao aberto, chave instalada, usuario existe)",
             ok and "PORTAO-ABERTO" in seg and "CHAVE-SIM" in seg and "MUSE-SIM" in seg)
        rc, out = ssh_chave_vm("whoami")
        nota("boot3: ssh muse entra apos o boot, sem religar", rc == 0 and "muse" in out)
        nota("boot3: shell reabriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "auditoria", "Auditoria da Muse: LIGADA", 180)
        nota("boot3: estado mostra LIGADA", ok)
        g.enviar("sair"); g.esperar("MODO TESTE", 120)
    finally:
        g.desligar()
    nota("boot3: VM desligou", g.qemu.poll() is not None)
finally:
    httpd.terminate()
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO: %d/%d ===" % (ok, len(resultados)), flush=True)
    with open(os.path.join(BASE, "logs", "aceite105.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO: %d/%d ===\n" % (ok, len(resultados)))
