#!/usr/bin/env python3
# Aceite do acesso de auditoria (build105) em CHROOT Alpine real —
# o userland e o do proprio OS (overlay da 9.1.1 + delta build105):
# auditoria.sh, auditoria-logins.sh, evento.py, o shell Propria
# 9.5.3 no motor C e o dropbear sao REAIS. Dubles apenas de nft e
# tailscale (a caixa nao pode mexer no firewall do hospedeiro nem
# entrar na tailnet do dono). Logs em build105/logs/aceite-chroot.log.
import os
import subprocess
import sys
import time

BASE = "/home/hatch/workspace/propria-os/build105"
ROOT = BASE + "/rootfs2"
LOG = BASE + "/logs/aceite-chroot.log"
SHIM = "/opt/propria/shims:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
PUB = open(os.path.expanduser("~/.ssh/id_ed25519.pub")).read().strip()

resultados = []
os.makedirs(BASE + "/logs", exist_ok=True)
logf = open(LOG, "a")


def reg(ok, nome):
    resultados.append((ok, nome))
    linha = ("OK: " if ok else "FALHOU: ") + nome
    print(linha, flush=True)
    logf.write(linha + "\n")
    logf.flush()


def ch(cmd, timeout=120, inp=None):
    script = "export PATH=%s; %s" % (SHIM, cmd)
    r = subprocess.run(["chroot", ROOT, "/bin/sh", "-c", script],
                       capture_output=True, text=True, timeout=timeout,
                       input=inp)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def hosp(caminho):
    return os.path.join(ROOT, caminho.lstrip("/"))


def ssh(comando, chave="~/.ssh/id_ed25519", extra=None):
    cmd = ["ssh", "-p", "10022", "-o", "StrictHostKeyChecking=no",
           "-o", "UserKnownHostsFile=/dev/null", "-o", "ConnectTimeout=10",
           "-o", "BatchMode=yes", "-T"]
    if chave:
        cmd += ["-i", os.path.expanduser(chave), "-o", "IdentitiesOnly=yes"]
    if extra:
        cmd += extra
    cmd += ["muse@127.0.0.1", comando]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=40)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def ultimos():
    rc, out = ch("python3 /opt/propria/sistema/evento.py ultimos")
    return out


def matar_do_chroot():
    # Mata processos cujo root e esta rootfs (dropbear/syslogd/vigia
    # de corridas anteriores) — pelo /proc, sem padrao textual.
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            if os.readlink("/proc/%s/root" % pid) != ROOT:
                continue
            cmd = open("/proc/%s/cmdline" % pid, "rb").read()
            if b"dropbear" in cmd or b"syslogd" in cmd or \
                    b"auditoria-logins" in cmd:
                os.kill(int(pid), 9)
        except Exception:
            pass


def main():
    matar_do_chroot()
    time.sleep(1)
    # ---- preparo: estado de runtime pos-boot ------------------------
    # O boot projeta os componentes nos caminhos reais (02-componentes);
    # aqui aplicamos as arvores completas 9.5.3/9.4.1 por cima do
    # overlay da 9.1.1, que e o estado real do sistema rodando.
    for comp in ["shell", "servicos"]:
        p1 = subprocess.Popen(["tar", "-cf", "-", "-C",
                               BASE + "/componentes/" + comp, "."],
                              stdout=subprocess.PIPE)
        subprocess.run(["tar", "-xf", "-", "--no-same-owner", "-C", ROOT],
                       stdin=p1.stdout, capture_output=True)
        p1.wait()
    # garante o dados como ponto de montagem (invariante do OS):
    # tmpfs proprio — bind da mesma fs nao muda o st_dev e o
    # mountpoint do busybox nao reconheceria.
    subprocess.run(["umount", hosp("opt/propria/dados")],
                   capture_output=True)
    r = subprocess.run(["mount", "-t", "tmpfs", "-o", "size=32M",
                        "tmpfs", hosp("opt/propria/dados")],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print("FALHOU: montar tmpfs no dados: " + r.stderr, flush=True)
        return 1
    os.makedirs(hosp("opt/propria/dados/.config"), exist_ok=True)
    os.makedirs(hosp("opt/propria/dados/.sistema"), exist_ok=True)
    # o umask deste ambiente (0007) criaria 770 root — no OS real o
    # .config nasce 755; sem atravessar o .config o dropbear (uid do
    # usuario) nao alcanca o authorized_keys.
    os.chmod(hosp("opt/propria/dados/.config"), 0o755)
    os.chmod(hosp("opt/propria/dados/.sistema"), 0o755)
    # ---- preparo: estado limpo ------------------------------------
    for p in ["opt/propria/dados/.config/auditoria.conf",
              "opt/propria/dados/.config/tailscale-login.txt",
              "var/log/messages", "tmp/auditoria-logins.pid",
              "dev/log"]:
        try:
            os.unlink(hosp(p))
        except OSError:
            pass
    for f in os.listdir(hosp("tmp/shim-nft")):
        os.unlink(hosp("tmp/shim-nft/" + f))
    os.makedirs(hosp("run"), exist_ok=True)
    os.makedirs(hosp("etc/dropbear"), exist_ok=True)
    with open(hosp("opt/propria/dados/marcador-auditoria.txt"), "w") as f:
        f.write("MARCA-DADOS-105\n")
    os.chmod(hosp("opt/propria/dados/marcador-auditoria.txt"), 0o644)
    ch("deluser muse 2>/dev/null; rm -rf /opt/propria/dados/.config/muse; true")

    # ---- 1. sintaxe ------------------------------------------------
    rc, _ = ch("sh -n /opt/propria/sistema/auditoria.sh && "
               "sh -n /opt/propria/sistema/auditoria-logins.sh")
    reg(rc == 0, "chroot: sintaxe dos scripts de auditoria")

    # ---- 2. aplicar com o padrao DESLIGADO -------------------------
    rc, out = ch("sh /opt/propria/sistema/auditoria.sh aplicar")
    reg(os.path.exists(hosp("tmp/shim-nft/inet-auditoria")),
        "chroot aplicar(padrao): portao aplicado (tabela auditoria existe)")
    gate = ""
    try:
        gate = open(hosp("tmp/shim-nft/ultimo-arquivo.nft")).read()
    except OSError:
        pass
    reg('iifname "tailscale0"' in gate and
        "tcp dport { 22, 3389 } drop" in gate and "priority -10" in gate,
        "chroot aplicar(padrao): regra fecha 22+3389 SO na tailscale0")
    passwd = open(hosp("etc/passwd")).read()
    reg("\nmuse:" not in "\n" + passwd,
        "chroot aplicar(padrao): usuario muse ainda nao existe")
    r = subprocess.run(["pgrep", "-f", "auditoria-logins.sh"],
                       capture_output=True, text=True)
    reg(r.returncode == 0, "chroot aplicar: vigia de logins rodando")

    # ---- 3. estado inicial -----------------------------------------
    rc, out = ch("sh /opt/propria/sistema/auditoria.sh estado")
    reg("ESTADO=desligado" in out and "PORTAO=fechado" in out,
        "chroot: estado inicial DESLIGADO com portao fechado")
    reg("TESTE=ausente" in out,
        "chroot: estado avisa que falta o usuario de teste muse-teste")

    # ---- 4. ligar ---------------------------------------------------
    rc, out = ch("sh /opt/propria/sistema/auditoria.sh ligar")
    reg("ESTADO=ligado" in out, "chroot: auditoria ligar -> ESTADO=ligado")
    reg("TS=aguardando-login" in out,
        "chroot: ligar detecta Tailscale aguardando o login do dono")
    passwd = open(hosp("etc/passwd")).read()
    reg("\nmuse:" in "\n" + passwd, "chroot: usuario muse criado")
    shadow = open(hosp("etc/shadow")).read()
    reg(any(l.startswith("muse:*:") for l in shadow.splitlines()),
        "chroot: shadow do muse e '*' (login por senha impossivel)")
    ak = hosp("opt/propria/dados/.config/muse/.ssh/authorized_keys")
    conteudo = open(ak).read().strip() if os.path.exists(ak) else ""
    reg(conteudo.split()[:2] == PUB.split()[:2],
        "chroot: authorized_keys = chave publica desta VM")
    reg(os.path.exists(ak) and
        (os.stat(ak).st_mode & 0o777) == 0o600 and
        (os.stat(os.path.dirname(ak)).st_mode & 0o777) == 0o700,
        "chroot: permissoes .ssh 700 / authorized_keys 600")
    reg(not os.path.exists(hosp("tmp/shim-nft/inet-auditoria")),
        "chroot: ligar ABRE o portao (tabela removida)")
    reg("auditoria ligada" in ultimos(),
        "chroot: evento 'auditoria ligada' na corrente de eventos")
    login_txt = ""
    try:
        login_txt = open(hosp("opt/propria/dados/.config/"
                              "tailscale-login.txt")).read()
    except OSError:
        pass
    reg("login.tailscale.com" in login_txt,
        "chroot: link de login do Tailscale gravado p/ o dono")
    conf = hosp("opt/propria/dados/.config/auditoria.conf")
    reg(os.path.exists(conf) and
        open(conf).read().strip() == "estado=ligado" and
        (os.stat(conf).st_mode & 0o777) == 0o600,
        "chroot: estado 'ligado' persiste em auditoria.conf (600)")

    # ---- 5. dropbear real + syslog ---------------------------------
    # syslogd: pelo socket /dev/log do chroot (pidof casaria com
    # processos do hospedeiro). dropbear SEM -E, como em producao
    # (80-ssh.start): com -E ele nao loga no syslog e o vigia nao
    # teria o que consumir.
    ch("[ -S /dev/log ] || /sbin/syslogd")
    ch("nohup /usr/sbin/dropbear -R -p 10022 >/dev/null 2>&1 &")
    time.sleep(2)
    import socket
    banner = ""
    try:
        s = socket.create_connection(("127.0.0.1", 10022), timeout=5)
        banner = s.recv(64).decode("utf-8", "replace")
        s.close()
    except OSError:
        pass
    if not banner.startswith("SSH-"):
        try:
            logf.write("SEG-DROPBEAR: " +
                       open(hosp("tmp/dropbear.log")).read()[-800:] + "\n")
            logf.flush()
        except OSError:
            pass
    reg(banner.startswith("SSH-"), "chroot: dropbear ouvindo na 10022")

    # ---- 6. SSH real -------------------------------------------------
    rc, out = ssh("whoami")
    reg(rc == 0 and out.strip() == "muse",
        "chroot: SSH com a chave desta VM ENTRA (whoami=muse)")
    rc, out = ssh("cat /opt/propria/dados/marcador-auditoria.txt")
    reg("MARCA-DADOS-105" in out,
        "chroot: sessao SSH le o disco de dados")
    subprocess.run(["ssh-keygen", "-t", "ed25519", "-N", "", "-q",
                    "-f", "/tmp/chave-errada105"], capture_output=True)
    rc, out = ssh("whoami", chave="/tmp/chave-errada105")
    reg(rc != 0 and "Permission denied" in out,
        "chroot: SSH com chave ERRADA recusado")
    rc, out = ssh("whoami", chave=None,
                  extra=["-o", "PreferredAuthentications=password",
                         "-o", "NumberOfPasswordPrompts=0"])
    reg(rc != 0, "chroot: SSH por SENHA recusado (conta sem senha)")

    # ---- 7. vigia registra o login ----------------------------------
    time.sleep(9)
    try:
        msgs = open(hosp("var/log/messages")).read()
    except OSError:
        msgs = ""
    reg("Pubkey auth succeeded for 'muse'" in msgs,
        "chroot: dropbear autenticou a chave da VM (linha no syslog)")
    reg("login ssh: muse" in ultimos(),
        "chroot: vigia registrou 'login ssh: muse' nos eventos")

    # ---- 8. desligar --------------------------------------------------
    rc, out = ch("sh /opt/propria/sistema/auditoria.sh desligar")
    reg("ESTADO=desligado" in out, "chroot: auditoria desligar")
    reg(not os.path.exists(ak),
        "chroot: desligar REMOVE o authorized_keys")
    reg(os.path.exists(hosp("tmp/shim-nft/inet-auditoria")),
        "chroot: desligar FECHA o portao de novo")
    reg("auditoria desligada" in ultimos(),
        "chroot: evento 'auditoria desligada' na corrente")
    rc, out = ssh("whoami")
    reg(rc != 0, "chroot: apos desligar, a chave da VM nao entra mais")

    # ---- 9. aplicar recria o usuario (ex.: /etc novo) -----------------
    ch("sh /opt/propria/sistema/auditoria.sh ligar")
    ch("deluser muse")
    passwd = open(hosp("etc/passwd")).read()
    reg("\nmuse:" not in "\n" + passwd,
        "chroot: usuario apagado (simula raiz nova)")
    ch("sh /opt/propria/sistema/auditoria.sh aplicar")
    passwd = open(hosp("etc/passwd")).read()
    reg("\nmuse:" in "\n" + passwd and os.path.exists(ak),
        "chroot: aplicar (hook de boot) recria usuario e chave")
    rc, out = ssh("whoami")
    reg(rc == 0 and out.strip() == "muse",
        "chroot: SSH volta a entrar apos o aplicar do boot")

    # ---- 10. shell Propria real (motor C, 9.5.3) ----------------------
    comandos = "ajuda\nauditoria\nauditoria desligar\nauditoria\nsair\n"
    rc, out = ch("cd /opt/propria && ./propria-c sistema/propria_os.propria",
                 timeout=240, inp=comandos)
    logf.write("SEG-SHELL: " + out[-1500:] + "\n")
    logf.flush()
    reg("auditoria - acesso de auditoria da Muse" in out,
        "shell 9.5.3: ajuda lista o comando auditoria")
    reg("Auditoria da Muse: LIGADA" in out,
        "shell 9.5.3: 'auditoria' mostra LIGADA")
    reg("Auditoria da Muse: DESLIGADA" in out,
        "shell 9.5.3: 'auditoria desligar' pela shell funciona")

    # ---- limpeza -------------------------------------------------------
    matar_do_chroot()

    ok = sum(1 for r, _ in resultados if r)
    print("\n=== CHROOT: %d/%d ===" % (ok, len(resultados)), flush=True)
    logf.write("=== CHROOT: %d/%d ===\n" % (ok, len(resultados)))
    logf.close()
    return 0 if ok == len(resultados) else 1


if __name__ == "__main__":
    sys.exit(main())
