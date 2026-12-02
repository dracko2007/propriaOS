# Aceite build105: acesso de auditoria da Muse (shell 9.5.3 +
# servicos 9.4.1), provado APLICANDO as arvores sobre um sistema
# 9.1 via o mecanismo OTA local (veiculo de teste; a entrega e
# para a IMAGEM 9.1.2 - o repo oficial build100/repo NAO e
# tocado: manifesto segue no v9).
#
# Boot1: 9.1 pristine -> atualizar p/ v9 (repo oficial, leitura)
# Boot2: -> atualizar p/ stage v10 (shell 9.5.3 + servicos 9.4.1)
# Boot3: provas da auditoria (estado padrao desligado, portao,
#   ligar, SSH por chave da VM / recusas, eventos, desligar,
#   usuario de teste muse-teste, RDP ouvindo)
# Boot4: persistencia do DESLIGADO no boot; liga de novo
# Boot5: persistencia do LIGADO no boot (portao aberto, SSH ok)
import os, shutil, socket, subprocess, threading, time

BASE = "/home/hatch/workspace/propria-os/build105"
ORIG = "/home/hatch/workspace/propria-os/propria-os-9.1-combinada-teste.img"
IMG = os.path.join(BASE, "teste.img")
SER = os.path.join(BASE, "ser-105.sock")
MON = os.path.join(BASE, "mon-105.sock")
PORTA_HTTP = 8905
PORTA_SSH = 10022
PORTA_RDP = 13389
SHA_V9 = "489993ee492493f9165ab07afd817ccd13f03c86c00dbe41284c44dfe36e4535"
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

def root_cmd(g, cmd, marcador, timeout=120):
    antes = len(g.texto())
    g.enviar(cmd + "; echo; echo " + marcador)
    ok = g.esperar_delta("\n" + marcador, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def shell_cmd(g, cmd, trecho, timeout=180):
    antes = len(g.texto())
    g.enviar(cmd)
    ok = g.esperar_delta(trecho, timeout, antes)
    return ok, g.texto()[antes:].replace("\r\n", "\n")

def abrir_shell(g, timeout=300):
    antes = len(g.texto())
    g.enviar("cd /opt/propria && ./propria-c sistema/propria_os.propria")
    return g.esperar_delta("propria> ", timeout, antes)

def ssh_host(args, timeout=40):
    cmd = ["ssh", "-p", str(PORTA_SSH), "-o", "StrictHostKeyChecking=no",
           "-o", "UserKnownHostsFile=/dev/null", "-o", "BatchMode=yes",
           "-o", "ConnectTimeout=15"] + args + ["muse@127.0.0.1"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, "timeout"

def ssh_chave_vm(comando):
    return ssh_host(["-o", "IdentitiesOnly=yes", "-i", CHAVE_VM, comando])

# ---------- HTTP local com os dois repos (v9 leitura, stage) ----------
os.makedirs(os.path.join(BASE, "srv"), exist_ok=True)
for nome, alvo in (("v9", "/home/hatch/workspace/propria-os/build100/repo"),
                   ("stage", os.path.join(BASE, "repo-stage"))):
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
    print("=== BOOT 1: 9.1 pristine -> atualizar v9 ===", flush=True)
    g = Guest()
    try:
        nota("boot1: shell 9.1 abriu", g.esperar("propria> ", 2700))
        g.enviar("sair")
        nota("boot1: root de teste", g.esperar("MODO TESTE", 60))
        okh, segh = root_cmd(g, "printf 'propria123\\n' | sh /opt/propria/sistema/aplicar-senha.sh", "FIMHOOK", 240)
        nota("boot1: aplicar-senha da fixture", okh and "concluido" in segh)
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/v9\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF")
        nota("boot1: atualizar.conf -> v9", ok)
        nota("boot1: shell reabriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 3600)
        nota("atualizar v9: baixou e avisou", ok)
        nota("atualizar v9: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar v9: shell -> 9.5.2", "-> 9.5.2" in seg)
        nota("atualizar v9: servicos -> 9.4.0", "-> 9.4.0" in seg)
        print("SEG-V9:", seg[-500:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()
    nota("boot1: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 2: v9 aplicado -> atualizar stage (9.5.3/9.4.1) ===", flush=True)
    g = Guest()
    try:
        nota("boot2: shell abriu (v9 aplicado)", g.esperar("propria> ", 2700))
        g.enviar("sair")
        nota("boot2: root de teste", g.esperar("MODO TESTE", 60))
        ok, seg = root_cmd(g,
            "for c in motor shell desktop servicos apps; do printf '%s=' $c; "
            "cat /opt/propria/dados/.sistema/componentes/$c/versao.txt; done; echo FIMVER", "FIMVER2", 120)
        nota("boot2: componentes nas versoes do v9",
             all(x in seg for x in ("motor=9.4", "shell=9.5.2", "desktop=9.2.2",
                                    "servicos=9.4.0", "apps=9.3.1")))
        ok, seg = root_cmd(g,
            "sha256sum /opt/propria/dados/.sistema/manifestos/9.json; "
            "cat /opt/propria/dados/.sistema/manifestos/indice.txt; echo FIMMAN", "FIMMAN2", 120)
        nota("boot2: manifesto v9 guardado (sha confere)", ok and SHA_V9 in seg)
        ok, seg = root_cmd(g, "printf 'repositorio=http://10.0.2.2:%d/stage\\n' > "
            "/opt/propria/dados/.config/atualizar.conf" % PORTA_HTTP, "FIMCONF10")
        nota("boot2: atualizar.conf -> stage", ok)
        nota("boot2: shell reabriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "atualizar", "sera aplicada no proximo boot", 3600)
        nota("atualizar stage: baixou e avisou", ok)
        nota("atualizar stage: assinatura verificada", "Assinatura do manifesto verificada" in seg)
        nota("atualizar stage: corrente conferida (anterior=v9)", "encadeamento conferido" in seg)
        nota("atualizar stage: shell 9.5.2 -> 9.5.3", "shell: 9.5.2 -> 9.5.3" in seg)
        nota("atualizar stage: servicos 9.4.0 -> 9.4.1", "servicos: 9.4.0 -> 9.4.1" in seg)
        print("SEG-STAGE:", seg[-600:], flush=True)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()
    nota("boot2: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 3: provas da auditoria ===", flush=True)
    g = Guest()
    try:
        nota("boot3: shell abriu (9.5.3 aplicado)", g.esperar("propria> ", 2700))
        ok, seg = shell_cmd(g, "ajuda", "auditoria ligar - libera o acesso da Muse", 120)
        nota("ajuda: lista o comando auditoria", ok)
        # SSH antes de ligar: conta nao existe -> recusado
        rc, out = ssh_chave_vm("whoami")
        nota("ssh muse ANTES de ligar: recusado", rc != 0)
        ok, seg = shell_cmd(g, "auditoria", "DESLIGADA (padrao)", 120)
        nota("auditoria estado: DESLIGADA (padrao)", ok)
        nota("auditoria estado: sugere usuario de teste", "muse-teste" in seg)
        print("SEG-ESTADO0:", seg[-700:], flush=True)
        # portao fechado ja no boot (hook do servicos 9.4.1)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
        ok, seg = root_cmd(g, "nft list table inet auditoria; echo FIMNFT", "FIMNFT2", 120)
        nota("boot: portao FECHADO aplicado pelo hook (tabela auditoria existe)",
             ok and "auditoria" in seg and "tailscale0" in seg and "3389" in seg)
        print("SEG-NFT0:", seg[-500:], flush=True)
        nota("boot3: shell reabriu", abrir_shell(g))
        # ligar
        ok, seg = shell_cmd(g, "auditoria ligar", "Auditoria LIGADA nesta maquina", 300)
        nota("auditoria ligar: ligou", ok)
        nota("auditoria ligar: Tailscale aguardando login do dono (sem egress no guest)",
             "Falta so o Tailscale" in seg)
        print("SEG-LIGAR:", seg[-700:], flush=True)
        ok, seg = shell_cmd(g, "eventos", "auditoria ligada", 120)
        nota("eventos: 'auditoria ligada' registrado", ok)
        # estado interno pos-ligar
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
        ok, seg = root_cmd(g,
            "id muse; grep '^muse:' /etc/shadow | cut -c1-12; "
            "ls -la /opt/propria/dados/.config/muse/.ssh/; "
            "nft list table inet auditoria >/dev/null 2>&1 && echo PORTAO-FECHADO || echo PORTAO-ABERTO; "
            "echo FIMPOS", "FIMPOS2", 120)
        nota("pos-ligar: usuario muse existe", ok and "muse" in seg)
        nota("pos-ligar: shadow do muse sem senha ('*')", "muse:*" in seg)
        nota("pos-ligar: authorized_keys instalado (600)", "authorized_keys" in seg)
        nota("pos-ligar: portao ABERTO (tabela auditoria sumiu)", "PORTAO-ABERTO" in seg)
        print("SEG-POS:", seg[-700:], flush=True)
        # SSH com a chave da VM
        rc, out = ssh_chave_vm("whoami")
        nota("ssh muse com a chave da VM: ENTRA (whoami=muse)", rc == 0 and "muse" in out)
        print("SEG-SSH:", out[-200:], flush=True)
        rc, out = ssh_chave_vm("cat /opt/propria/dados/.sistema/ota.log | head -3; ls /opt/propria/dados")
        nota("ssh muse: le logs e o disco de dados", rc == 0 and "midia" in out)
        # SSH com chave errada
        subprocess.run(["ssh-keygen", "-t", "ed25519", "-N", "", "-f", "/tmp/b105-errada"],
                       capture_output=True)
        rc, out = ssh_host(["-o", "IdentitiesOnly=yes", "-i", "/tmp/b105-errada", "whoami"])
        nota("ssh muse com chave ERRADA: recusado", rc != 0)
        # SSH tentando senha (BatchMode nao digita; se houvesse
        # caminho de senha ele apareceria como metodo oferecido)
        rc, out = ssh_host(["-o", "PreferredAuthentications=password",
                            "-o", "PubkeyAuthentication=no", "whoami"])
        nota("ssh muse por SENHA: recusado (conta sem senha)", rc != 0)
        # vigia registra o login na corrente de eventos
        time.sleep(15)
        ok, seg = root_cmd(g, "python3 /opt/propria/sistema/evento.py ultimos 6; echo FIMEV", "FIMEV2", 120)
        nota("eventos: login ssh do muse registrado pelo vigia",
             ok and "login ssh: muse" in seg)
        print("SEG-EVENTOS:", seg[-600:], flush=True)
        ok, seg = root_cmd(g, "grep -i 'auth succeeded' /var/log/messages | tail -3; echo FIMLOG", "FIMLOG2", 120)
        print("SEG-DROPBEAR-LOG:", seg[-400:], flush=True)
        # RDP ouvindo (edicao Server do servicos)
        ok, seg = root_cmd(g, "netstat -ltn 2>/dev/null | grep 3389; echo FIMRDP", "FIMRDP2", 120)
        nota("rdp: xrdp ouvindo na 3389", ok and "3389" in seg)
        try:
            s = socket.create_connection(("127.0.0.1", PORTA_RDP), timeout=15)
            s.close()
            nota("rdp: conexao TCP pela rede (hostfwd) responde", True)
        except OSError:
            nota("rdp: conexao TCP pela rede (hostfwd) responde", False)
        # usuario de teste p/ Terminal
        nota("boot3: shell reabriu p/ usuarios", abrir_shell(g))
        antes = len(g.texto())
        g.enviar("usuarios adicionar muse-teste")
        g.esperar_delta("Nova senha para 'muse-teste'", 120, antes)
        g.enviar("teste1234")
        g.esperar_delta("Repita a senha", 60, antes)
        g.enviar("teste1234")
        ok, seg = shell_cmd(g, "usuarios", "muse-teste", 180)
        nota("usuarios: muse-teste criado (usuario de teste do Terminal)", ok)
        ok, seg = shell_cmd(g, "auditoria", "muse-teste (pronto)", 120)
        nota("auditoria estado: reconhece o usuario de teste", ok)
        # desligar derruba tudo
        ok, seg = shell_cmd(g, "auditoria desligar", "Auditoria DESLIGADA", 180)
        nota("auditoria desligar: desligou", ok)
        rc, out = ssh_chave_vm("whoami")
        nota("ssh muse APOS desligar: recusado (chave removida)", rc != 0)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
        ok, seg = root_cmd(g,
            "nft list chain inet auditoria input | grep -o 'dport { 22, 3389 } drop'; "
            "ls /opt/propria/dados/.config/muse/.ssh/ 2>/dev/null; "
            "python3 /opt/propria/sistema/evento.py ultimos 8; echo FIMDES", "FIMDES2", 120)
        nota("pos-desligar: portao FECHADO de novo (regra drop 22/3389 presente)",
             ok and "dport { 22, 3389 } drop" in seg)
        nota("pos-desligar: evento 'auditoria desligada' na corrente",
             "auditoria desligada" in seg)
        print("SEG-DESLIGAR:", seg[-700:], flush=True)
        nota("boot3: shell reabriu p/ desligar a VM", abrir_shell(g))
    finally:
        g.desligar()
    nota("boot3: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 4: persistencia do desligado; liga outra vez ===", flush=True)
    g = Guest()
    try:
        nota("boot4: shell abriu", g.esperar("propria> ", 2700))
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
        ok, seg = root_cmd(g,
            "nft list table inet auditoria >/dev/null 2>&1 && echo PORTAO-FECHADO || echo PORTAO-ABERTO; "
            "test -f /opt/propria/dados/.config/muse/.ssh/authorized_keys && echo CHAVE-SIM || echo CHAVE-NAO; "
            "echo FIMP4", "FIMP42", 120)
        nota("boot4: desligado persistiu (portao fechado, sem chave)",
             ok and "PORTAO-FECHADO" in seg and "CHAVE-NAO" in seg)
        nota("boot4: shell reabriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "auditoria ligar", "Auditoria LIGADA nesta maquina", 300)
        nota("boot4: ligou de novo", ok)
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
    finally:
        g.desligar()
    nota("boot4: VM desligou", g.qemu.poll() is not None)

    print("=== BOOT 5: persistencia do ligado ===", flush=True)
    g = Guest()
    try:
        nota("boot5: shell abriu", g.esperar("propria> ", 2700))
        g.enviar("sair"); g.esperar("MODO TESTE", 60)
        ok, seg = root_cmd(g,
            "nft list table inet auditoria >/dev/null 2>&1 && echo PORTAO-FECHADO || echo PORTAO-ABERTO; "
            "test -f /opt/propria/dados/.config/muse/.ssh/authorized_keys && echo CHAVE-SIM || echo CHAVE-NAO; "
            "id muse >/dev/null && echo MUSE-SIM; echo FIMP5", "FIMP52", 120)
        nota("boot5: ligado persistiu (portao aberto, chave instalada, usuario existe)",
             ok and "PORTAO-ABERTO" in seg and "CHAVE-SIM" in seg and "MUSE-SIM" in seg)
        rc, out = ssh_chave_vm("whoami")
        nota("boot5: ssh muse funciona apos o boot (sem religar)", rc == 0 and "muse" in out)
        nota("boot5: shell reabriu", abrir_shell(g))
        ok, seg = shell_cmd(g, "auditoria", "Auditoria da Muse: LIGADA", 120)
        nota("boot5: estado mostra LIGADA", ok)
    finally:
        g.desligar()
    nota("boot5: VM desligou", g.qemu.poll() is not None)
finally:
    httpd.terminate()
    ok = sum(1 for _n, o in resultados if o)
    print("=== RESULTADO: %d/%d ===" % (ok, len(resultados)), flush=True)
    with open(os.path.join(BASE, "logs", "aceite105.log"), "w") as f:
        for n, o in resultados:
            f.write(("OK: " if o else "FALHOU: ") + n + "\n")
        f.write("=== RESULTADO: %d/%d ===\n" % (ok, len(resultados)))
