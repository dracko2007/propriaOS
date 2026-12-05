# usuarios.py - usuarios do Propria OS Server (Etapa 8, shell 9.4.0).
#
# Chamado pelo shell Propria (comando 'usuarios'):
#   usuarios.py listar
#   usuarios.py criar <nome> <arquivo-da-senha>
#   usuarios.py remover <nome>
#
# Desenho da senha (Etapa 8): quem pede a senha e o proprio shell
# Propria, no console: ele desliga o eco do terminal (stty -echo via
# executar_cmd - o filho herda o tty), le a senha duas vezes com
# leia(), confere, e grava a senha num arquivo temporario em
# dados/.sistema/ (modo por umask do root; vida de segundos). Este
# script le a primeira linha desse arquivo e o APAGA ao fim, em
# qualquer caminho. A senha nunca vai para log nem para a
# corrente de eventos (so o evento 'usuario-criado: <nome>',
# sem a senha) e nao vai por argv - com UMA excecao forcada
# (build107/S2): a CLI do File Browser v2.32 so aceita a senha
# de 'users add/update' pela linha de comando (sem stdin nem
# variavel de ambiente; provado contra o binario embarcado).
# A exposicao em /proc/<pid>/cmdline durante essa chamada
# curta e mitigada pelo hidepid=2 do /proc (10-firewall.start
# do servicos): so root e o dono do processo leem o argv.
#
# O que 'criar' faz, na ordem:
#   1) valida o nome (minusculas/digitos/_; recusa reservados e
#      qualquer nome ja presente em /etc/passwd);
#   2) pasta dados/usuarios/<nome> (dono = o usuario, modo 700);
#   3) usuario do sistema (adduser, home = a pasta dele em dados/,
#      shell /bin/sh - ele precisa de sessao X via xrdp; o login SSH
#      com a mesma senha tambem funciona, so rede local - ver NOTAS);
#   4) senha do sistema (chpasswd) + persistencia: a linha do
#      /etc/shadow vai para dados/.config/usuarios.shadow e o nome
#      para dados/.config/usuarios-lista.txt - e dai que o
#      05-usuarios.start (servicos) recria os usuarios a cada boot,
#      porque /etc vive em RAM;
#   5) usuario Samba (smbpasswd, passdb.tdb que ja persiste em
#      dados/.config) - o compartilhamento [usuarios] do smb.conf
#      aceita o grupo propriausers; a pasta alheia continua
#      inacessivel porque o modo 700 manda no sistema de arquivos;
#   6) usuario do painel (File Browser) com ESCOPO =
#      /usuarios/<nome> (o painel serve dados/arquivos e o starter
#      50-webui mantem o link arquivos/usuarios -> ../usuarios);
#      o servico e parado/reiniciado como no aplicar-senha.sh;
#   7) conta no Nextcloud, se ele estiver ativo (melhor esforco:
#      falha aqui NAO desfaz o usuario - fica registrada no log);
#   8) evento na corrente (evento.py): 'usuario-criado: <nome>'.
#
# 'remover': apaga as contas (sistema, Samba, painel, Nextcloud) e
# as linhas de persistencia, registra 'usuario-removido: <nome>' e
# MANTEM a pasta dados/usuarios/<nome> intacta (dados do usuario
# nao se apagam por comando de conta; apagar a pasta e manual).
import os, re, subprocess, sys

DADOS = os.environ.get("PROPRIA_BASE_DADOS", "/opt/propria/dados")
CONF = os.path.join(DADOS, ".config")
LISTA = os.path.join(CONF, "usuarios-lista.txt")
SHADOW_ARQ = os.path.join(CONF, "usuarios.shadow")
FB_DB = os.path.join(CONF, "filebrowser.db")
RESERVADOS = {
    "root", "bin", "daemon", "adm", "lp", "sync", "shutdown", "halt",
    "mail", "news", "uucp", "operator", "nobody", "nas", "qbit",
    "admin", "ftp", "ssh", "polkitd", "chrony", "dbus", "smmsp",
}
NOME_RE = re.compile(r"^[a-z_][a-z0-9_]{1,15}$")


def rodar(args, entrada=None):
    return subprocess.run(args, input=entrada, capture_output=True,
                          text=True)


def evento(texto):
    ev = "/opt/propria/sistema/evento.py"
    if os.path.exists(ev):
        rodar(["python3", ev, "registrar", texto])


def nomes_passwd():
    nomes = set()
    try:
        with open("/etc/passwd", errors="replace") as f:
            for l in f:
                if ":" in l:
                    nomes.add(l.split(":", 1)[0])
    except OSError:
        pass
    return nomes


def lista_criados():
    try:
        with open(LISTA, errors="replace") as f:
            return [l.strip() for l in f if l.strip()]
    except OSError:
        return []


def salvar_lista(nomes):
    os.makedirs(CONF, exist_ok=True)
    with open(LISTA, "w") as f:
        for n in nomes:
            f.write(n + "\n")


def atualizar_shadow(nome):
    """Copia a linha atual de /etc/shadow de <nome> para o arquivo
    persistente (substituindo a linha antiga do mesmo nome)."""
    linha = None
    with open("/etc/shadow", errors="replace") as f:
        for l in f:
            if l.startswith(nome + ":"):
                linha = l.rstrip("\n")
                break
    if not linha:
        return False
    linhas = []
    if os.path.exists(SHADOW_ARQ):
        with open(SHADOW_ARQ, errors="replace") as f:
            linhas = [l.rstrip("\n") for l in f
                      if l.strip() and not l.startswith(nome + ":")]
    linhas.append(linha)
    os.makedirs(CONF, exist_ok=True)
    with open(SHADOW_ARQ, "w") as f:
        f.write("\n".join(linhas) + "\n")
    os.chmod(SHADOW_ARQ, 0o600)
    return True


def tirar_shadow(nome):
    if not os.path.exists(SHADOW_ARQ):
        return
    with open(SHADOW_ARQ, errors="replace") as f:
        linhas = [l for l in f if not l.startswith(nome + ":")]
    with open(SHADOW_ARQ, "w") as f:
        f.writelines(linhas)


def fb_parar():
    rodar(["killall", "filebrowser"])
    import time
    time.sleep(1)


def fb_subir():
    rodar(["/bin/sh", "/etc/local.d/50-webui.start"])


def fb_usuario(nome, senha, apagar=False):
    """Cria/atualiza (ou apaga) o usuario do painel com escopo na
    pasta dele. Retorna True se a CLI aceitou."""
    if not os.path.exists(FB_DB):
        return False
    fb_parar()
    try:
        # O root do banco precisa ser dados/arquivos para a CLI
        # resolver o escopo /usuarios/<nome> (pelo link que o
        # 50-webui.start mantem). Bancos criados antes da Etapa 8
        # nao tem o root gravado; gravar aqui e idempotente.
        rodar(["/usr/bin/filebrowser", "-d", FB_DB, "config", "set",
               "--root", "/opt/propria/dados/arquivos"])
        if apagar:
            r = rodar(["/usr/bin/filebrowser", "-d", FB_DB,
                       "users", "delete", nome])
            return r.returncode == 0
        escopo = "/usuarios/" + nome
        # build107/S2: 'senha' em argv aqui e no update abaixo e
        # o unico caminho que a CLI do File Browser v2.32 oferece
        # (ver cabecalho). Mitigacao: /proc com hidepid=2.
        r = rodar(["/usr/bin/filebrowser", "-d", FB_DB, "users", "add",
                   nome, senha, "--scope", escopo, "--locale", "pt-br",
                   "--perm.create", "--perm.modify", "--perm.delete",
                   "--perm.rename", "--perm.download", "--perm.share"])
        if r.returncode != 0:
            r = rodar(["/usr/bin/filebrowser", "-d", FB_DB, "users",
                       "update", nome, "--password", senha,
                       "--scope", escopo])
        return r.returncode == 0
    finally:
        fb_subir()


def nc_usuario(nome, senha, apagar=False):
    """Nextcloud (melhor esforco): conta com o mesmo nome/senha se o
    escritorio web estiver ativo neste aparelho."""
    occ = "/usr/share/webapps/nextcloud/console.php"
    if not (os.path.exists(occ) and
            os.path.exists("/opt/propria/dados/.sistema/nextcloud-ativo")):
        return None
    env = dict(os.environ)
    try:
        if apagar:
            r = subprocess.run(["php82", occ, "user:delete", nome],
                               capture_output=True, text=True,
                               cwd="/usr/share/webapps/nextcloud",
                               user="nobody", env=env)
        else:
            env["OC_PASS"] = senha
            r = subprocess.run(
                ["php82", occ, "user:add", "--password-from-env",
                 "--display-name", nome, nome],
                capture_output=True, text=True,
                cwd="/usr/share/webapps/nextcloud",
                user="nobody", env=env)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def listar():
    print("Usuarios do Propria OS Server:")
    print("  nas (principal) -> dados/ (compartilhamento [dados])")
    print("  admin (principal) -> painel web e torrent")
    criados = lista_criados()
    if not criados:
        print("  (nenhum usuario criado ainda - 'usuarios adicionar <nome>')")
    for n in criados:
        pasta = os.path.join(DADOS, "usuarios", n)
        existe = "pasta ok" if os.path.isdir(pasta) else "SEM PASTA"
        print("  %s -> dados/usuarios/%s/ (%s, painel: escopo so dessa pasta)"
              % (n, n, existe))
    return 0


def criar(nome, arq_senha):
    try:
        if not NOME_RE.match(nome or ""):
            print("usuarios: nome invalido '%s' - use 2 a 16 caracteres: "
                  "minusculas, digitos ou _, comecando por letra ou _" % nome)
            return 1
        if nome in RESERVADOS or nome in nomes_passwd():
            print("usuarios: '%s' ja e um usuario do sistema - escolha outro nome"
                  % nome)
            return 1
        if nome in lista_criados():
            print("usuarios: '%s' ja existe" % nome)
            return 1
        try:
            with open(arq_senha, errors="replace") as f:
                senha = f.readline().rstrip("\n")
        except OSError:
            print("usuarios: nao consegui ler a senha")
            return 1
        if not senha or ":" in senha:
            print("usuarios: senha invalida (vazia ou com ':')")
            return 1
        pasta = os.path.join(DADOS, "usuarios", nome)
        os.makedirs(os.path.join(DADOS, "usuarios"), exist_ok=True)
        # usuarios/ atravessavel (755); cada pasta de usuario e 700.
        os.chmod(os.path.join(DADOS, "usuarios"), 0o755)
        os.makedirs(pasta, exist_ok=True)
        r = rodar(["adduser", "-D", "-h", pasta, "-s", "/bin/sh", nome])
        if r.returncode != 0:
            print("usuarios: adduser falhou: %s" % (r.stderr or r.stdout).strip())
            return 1
        # grupo do compartilhamento [usuarios] do Samba
        rodar(["addgroup", "propriausers"])
        rodar(["addgroup", nome, "propriausers"])
        r = rodar(["chpasswd"], entrada="%s:%s\n" % (nome, senha))
        if r.returncode != 0:
            print("usuarios: chpasswd falhou")
            return 1
        import pwd
        pw = pwd.getpwnam(nome)
        os.chown(pasta, pw.pw_uid, pw.pw_gid)
        os.chmod(pasta, 0o700)
        atualizar_shadow(nome)
        nomes = lista_criados()
        nomes.append(nome)
        salvar_lista(nomes)
        r = rodar(["smbpasswd", "-a", "-s", nome],
                  entrada="%s\n%s\n" % (senha, senha))
        samba_ok = r.returncode == 0
        painel_ok = fb_usuario(nome, senha)
        nc = nc_usuario(nome, senha)
        evento("usuario-criado: " + nome)
        print("USUARIO-CRIADO: %s" % nome)
        print("  pasta: dados/usuarios/%s/ (dono %s, modo 700)" % (nome, nome))
        print("  sistema: login local e sessao remota (RDP, porta 3389)")
        print("  samba: %s (compartilhamento [usuarios])"
              % ("ok" if samba_ok else "FALHOU - ver log do samba"))
        print("  painel web (8082): %s (escopo: so a pasta dele)"
              % ("ok" if painel_ok else "FALHOU - banco do painel nao respondeu"))
        if nc is not None:
            print("  nextcloud (8083): %s"
                  % ("conta criada" if nc else "nao criada - ver server.log"))
        return 0
    finally:
        try:
            os.unlink(arq_senha)
        except OSError:
            pass


def remover(nome):
    if nome not in lista_criados():
        print("usuarios: '%s' nao e um usuario criado" % nome)
        return 1
    fb_usuario(nome, "", apagar=True)
    rodar(["smbpasswd", "-x", nome])
    nc_usuario(nome, "", apagar=True)
    rodar(["deluser", nome])
    tirar_shadow(nome)
    salvar_lista([n for n in lista_criados() if n != nome])
    evento("usuario-removido: " + nome)
    print("USUARIO-REMOVIDO: %s" % nome)
    print("  contas apagadas (sistema, samba, painel); a pasta")
    print("  dados/usuarios/%s/ foi MANTIDA (apague a mao se quiser)" % nome)
    return 0


def main():
    if len(sys.argv) < 2:
        print("uso: usuarios.py listar|criar <nome> <arq-senha>|remover <nome>")
        return 2
    cmd = sys.argv[1]
    if cmd == "listar":
        return listar()
    if cmd == "criar" and len(sys.argv) == 4:
        return criar(sys.argv[2], sys.argv[3])
    if cmd == "remover" and len(sys.argv) == 3:
        return remover(sys.argv[2])
    print("uso: usuarios.py listar|criar <nome> <arq-senha>|remover <nome>")
    return 2


if __name__ == "__main__":
    sys.exit(main())
