#!/usr/bin/env python3
"""build140-auditoria (FRENTE F): empacota a v32.5 (staging, NAO publica).

Evolucao do empacotar-v32.py da build139-luna-shell, com as
correcoes da Auditoria-PropriaOS-GitHub-v32-2026-12-13:

  5.7  Todo membro reconstruido e normalizado: uid = gid = 0 e
       uname = gname = "root", inclusive membros copiados da
       base e membros novos (a v32 herdava gid 65534 nogroup).
       Modos e a guarda de conteudo da build139 sao mantidos.
  5.8  Reprodutibilidade byte a byte: o fluxo gzip e aberto
       com mtime = 0 (gzip.GzipFile como fileobj) e TODOS os
       membros, copiados e novos, recebem mtime = MTIME_FIXO.
       MTIME_FIXO = 0 (constante desta e de qualquer rodada:
       reexecutar o empacotador sobre a mesma base e a mesma
       staging gera tarballs com sha256 identicos).
  5.10 Staging seguro: o pacote nasce em github-ota/v32.5.tmp/
       e so e renomeado para github-ota/v32.5/ no fim, depois
       que todas as guardas passam. Se
       github-ota/v32.5/manifesto.json ja existir, o script
       RECUSA rodar (nunca apaga staging ja publicado). A pasta
       github-ota/v32/ (base publicada) nunca e tocada: ela e
       so lida, e o hash do manifesto dela e conferido.

Cadeia: base = v32 publicada (github-ota/v32/, manifesto
sha256 e2ad06fad8824a766d339f0606daeae2475c750f136b23007c
df08ba038abee8). O walk-link manifesto-32.json/.sig e a copia
byte-exata do manifesto da v32. O manifesto novo traz
"versao": 32.5 e "anterior" = sha256 do manifesto da v32.

Componentes desta rodada (TODOS mudam):
  motor 9.18, shell 9.5.13, apps 9.3.35, desktop 9.4.30,
  servicos 9.4.34.
As tabelas MOD/NOVO abaixo comecam so com a troca do
./versao.txt de cada componente (o desktop e os servicos da
v32 trazem versao.txt defasado, 9.4.27 e 9.4.31; esta rodada
corrige isso tambem). O coordenador preenche o resto das
tabelas no fim, a partir dos relatorios das frentes A a E,
no formato do comentario de cada tabela.

Assinatura: Ed25519 com openssl pkeyutl e verificacao com a
chave publica (chaves em ~/workspace/propria-os/assinatura/).

PUBLICACAO (NAO implementada aqui; fluxo provado na v32 com
o helper existente ~/workspace/custom-connectors/
custom.github-ota/bin/gh_ota.py, ver o CONNECTOR.md dele).
Ordem de publicacao, exatamente nesta sequencia:
  1. sonda: gh_ota.py probe (prova o acesso, leitura inofensiva)
  2. gh_ota.py get-release (confere a release fixa "ota")
  3. publicar o walk-link: manifesto-32.json e
     manifesto-32.json.sig
  4. publicar os tarballs dos componentes: motor, shell,
     apps, desktop e, por ultimo entre eles, o servicos
     (o maior, cerca de 259 MB na v32; o publish faz upload
     com content-length explicito e timeout de 1 hora)
  5. publicar manifesto.json e manifesto.json.sig POR ULTIMO
     (so entao as maquinas enxergam a v32.5)
  6. conferir com get-release (nome e tamanho de cada asset)
     e baixar o manifesto.json publico sem credencial para
     provar que as maquinas instaladas alcancam o canal.

Uso:
  python3 empacotar-v32.5.py --check   (so valida e imprime
                                        o plano, nao escreve)
  python3 empacotar-v32.5.py           (monta o pacote)
"""
import argparse
import gzip
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B140 = RAIZ / "build140-auditoria"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V32 = ("e2ad06fad8824a766d339f0606daeae2475c750f136b2300"
           "7cdf08ba038abee8")

# 5.8: constante da reprodutibilidade. gzip com mtime 0 e
# mtime 0 em todos os membros do tar (copiados e novos).
MTIME_FIXO = 0

# ----------------------------------------------------------------
# Tabelas da rodada. Formato MOD: membro do tarball ->
# (arquivo na staging build140, modo final). Formato NOVO:
# membro -> (arquivo na staging build140, modo final,
# membro-irmao apos o qual o novo entra).
# O coordenador preenche a partir dos relatorios das frentes:
# FRENTE <letra>: <membro> -> (arquivo na staging build140, modo)
# ----------------------------------------------------------------

# motor 9.18 (staging: comp-motor/)
MOTOR_MOD = {
    "./versao.txt": (B140 / "comp-motor/versao.txt", 0o640),
    # FRENTE D: binario musl 9.18 compilado no chroot Alpine do
    # notebook do dono (sha256 64b3f667...); o fonte propria.c
    # nao e membro do tarball, viaja nas fontes do GitHub.
    "./opt/propria/propria-c": (B140 / "comp-motor/propria-c", 0o750),
}
MOTOR_NOVO = {
    # FRENTE <letra>: <membro> -> (arquivo na staging build140, modo, irmao)
}

# shell 9.5.13 (staging: comp-shell/)
SHELL_MOD = {
    "./versao.txt": (B140 / "comp-shell/versao.txt", 0o660),
    # FRENTE C: rede.sh (1.3, 3.7) e propria_os.propria (5.3)
    "./opt/propria/sistema/rede.sh": (
        B140 / "comp-shell/opt/propria/sistema/rede.sh", 0o750),
    "./opt/propria/sistema/propria_os.propria": (
        B140 / "comp-shell/opt/propria/sistema/propria_os.propria", 0o640),
}
SHELL_NOVO = {
    # FRENTE <letra>: <membro> -> (arquivo na staging build140, modo, irmao)
}

# apps 9.3.35 (staging: comp-apps/)
APPS_MOD = {
    "./versao.txt": (B140 / "comp-apps/versao.txt", 0o640),
    # FRENTES A/B/C/E: apps corrigidos (modos = os da base v32)
    "./opt/propria/apps/arquivos.propria": (
        B140 / "comp-apps/opt/propria/apps/arquivos.propria", 0o640),
    "./opt/propria/apps/atualizador.propria": (
        B140 / "comp-apps/opt/propria/apps/atualizador.propria", 0o640),
    "./opt/propria/apps/cadeia.propria": (
        B140 / "comp-apps/opt/propria/apps/cadeia.propria", 0o640),
    "./opt/propria/apps/calculadora.propria": (
        B140 / "comp-apps/opt/propria/apps/calculadora.propria", 0o660),
    "./opt/propria/apps/central.propria": (
        B140 / "comp-apps/opt/propria/apps/central.propria", 0o640),
    "./opt/propria/apps/cliente_torrent.propria": (
        B140 / "comp-apps/opt/propria/apps/cliente_torrent.propria", 0o640),
    "./opt/propria/apps/compartilhar.propria": (
        B140 / "comp-apps/opt/propria/apps/compartilhar.propria", 0o640),
    "./opt/propria/apps/configuracoes.propria": (
        B140 / "comp-apps/opt/propria/apps/configuracoes.propria", 0o640),
    "./opt/propria/apps/desligar.propria": (
        B140 / "comp-apps/opt/propria/apps/desligar.propria", 0o660),
    "./opt/propria/apps/instalador.propria": (
        B140 / "comp-apps/opt/propria/apps/instalador.propria", 0o640),
    "./opt/propria/apps/torrent.propria": (
        B140 / "comp-apps/opt/propria/apps/torrent.propria", 0o640),
    "./opt/propria/apps/vpn.propria": (
        B140 / "comp-apps/opt/propria/apps/vpn.propria", 0o640),
}
APPS_NOVO = {
    # FRENTE <letra>: <membro> -> (arquivo na staging build140, modo, irmao)
}

# desktop 9.4.30 (staging: comp-desktop/)
DESKTOP_MOD = {
    "./versao.txt": (B140 / "comp-desktop/versao.txt", 0o640),
    # FRENTE E: sessao por uid (4.1) no xinitrc e no desktop
    "./etc/propria/xinitrc": (
        B140 / "comp-desktop/etc/propria/xinitrc", 0o750),
    "./opt/propria/apps/desktop_sessao.propria": (
        B140 / "comp-desktop/opt/propria/apps/desktop_sessao.propria", 0o640),
}
DESKTOP_NOVO = {
    # FRENTE <letra>: <membro> -> (arquivo na staging build140, modo, irmao)
}

# servicos 9.4.34 (staging: comp-servicos/)
SERVICOS_MOD = {
    "./versao.txt": (B140 / "comp-servicos/versao.txt", 0o640),
    # FRENTES A/B/C/E: starters, nft, instalador, OTA, IA,
    # energia/vigia/tarefas (modos = os da base v32)
    "./etc/local.d/00-dados.start": (
        B140 / "comp-servicos/etc/local.d/00-dados.start", 0o750),
    "./etc/local.d/05-usuarios.start": (
        B140 / "comp-servicos/etc/local.d/05-usuarios.start", 0o750),
    "./etc/local.d/10-firewall.start": (
        B140 / "comp-servicos/etc/local.d/10-firewall.start", 0o750),
    "./etc/local.d/20-torrent.start": (
        B140 / "comp-servicos/etc/local.d/20-torrent.start", 0o750),
    "./etc/local.d/30-ftp.start": (
        B140 / "comp-servicos/etc/local.d/30-ftp.start", 0o750),
    "./etc/local.d/40-midia.start": (
        B140 / "comp-servicos/etc/local.d/40-midia.start", 0o750),
    "./etc/local.d/50-webui.start": (
        B140 / "comp-servicos/etc/local.d/50-webui.start", 0o750),
    "./etc/local.d/60-samba.start": (
        B140 / "comp-servicos/etc/local.d/60-samba.start", 0o750),
    "./etc/local.d/70-vpn.start": (
        B140 / "comp-servicos/etc/local.d/70-vpn.start", 0o750),
    "./etc/local.d/80-ssh.start": (
        B140 / "comp-servicos/etc/local.d/80-ssh.start", 0o750),
    "./etc/local.d/90-desktop.start": (
        B140 / "comp-servicos/etc/local.d/90-desktop.start", 0o750),
    "./etc/nftables/propria.nft": (
        B140 / "comp-servicos/etc/nftables/propria.nft", 0o640),
    "./opt/propria/sistema/instalador/instalar.py": (
        B140 / "comp-servicos/opt/propria/sistema/instalador/instalar.py", 0o750),
    "./opt/propria/sistema/ota/aplicar.py": (
        B140 / "comp-servicos/opt/propria/sistema/ota/aplicar.py", 0o640),
    "./opt/propria/sistema/ia/ia.py": (
        B140 / "comp-servicos/opt/propria/sistema/ia/ia.py", 0o640),
    "./opt/propria/sistema/energia.sh": (
        B140 / "comp-servicos/opt/propria/sistema/energia.sh", 0o755),
    "./opt/propria/sistema/app-vigia.sh": (
        B140 / "comp-servicos/opt/propria/sistema/app-vigia.sh", 0o755),
    "./opt/propria/sistema/tarefas.sh": (
        B140 / "comp-servicos/opt/propria/sistema/tarefas.sh", 0o750),
}
SERVICOS_NOVO = {
    # FRENTE C: starter de rede da edicao principal (5.3), apos
    # o 03-expandir e antes do 05-usuarios
    "./etc/local.d/04-rede.start": (
        B140 / "comp-servicos/etc/local.d/04-rede.start", 0o750,
        "./etc/local.d/03-expandir.start"),
    # FRENTE C: paradas ordenadas (2.9); o servico local roda os
    # .stop na parada - irmaos sao os .start correspondentes
    "./etc/local.d/20-torrent.stop": (
        B140 / "comp-servicos/etc/local.d/20-torrent.stop", 0o750,
        "./etc/local.d/20-torrent.start"),
    "./etc/local.d/40-midia.stop": (
        B140 / "comp-servicos/etc/local.d/40-midia.stop", 0o750,
        "./etc/local.d/40-midia.start"),
    "./etc/local.d/50-webui.stop": (
        B140 / "comp-servicos/etc/local.d/50-webui.stop", 0o750,
        "./etc/local.d/50-webui.start"),
    "./etc/local.d/70-vpn.stop": (
        B140 / "comp-servicos/etc/local.d/70-vpn.stop", 0o750,
        "./etc/local.d/70-vpn.start"),
    # FRENTE C: gancho do udhcpc (2.11), apos a pasta etc/udhcpc
    # nao existir na base, entra apos o starter 15-dns
    "./etc/udhcpc/post-bound": (
        B140 / "comp-servicos/etc/udhcpc/post-bound", 0o755,
        "./etc/local.d/15-dns.start"),
    # FRENTE C/coordenador: o default.script chama post-$1, logo
    # o renew precisa do post-renew (mesmo conteudo do bound)
    "./etc/udhcpc/post-renew": (
        B140 / "comp-servicos/etc/udhcpc/post-renew", 0o755,
        "./etc/local.d/15-dns.start"),
    # FRENTE A: identificar.sh passa a viajar por OTA (2.4)
    "./opt/propria/sistema/instalador/identificar.sh": (
        B140 / "comp-servicos/opt/propria/sistema/instalador/identificar.sh", 0o750,
        "./opt/propria/sistema/instalador/instalar.py"),
    # FRENTE C: default.script corrigido (2.12) passa a viajar
    # no servicos; na base ele so existe na ISO
    "./usr/share/udhcpc/default.script": (
        B140 / "comp-servicos/usr/share/udhcpc/default.script", 0o755,
        "./etc/local.d/15-dns.start"),
}

# nome -> (versao nova, MOD, NOVO, pasta da staging)
COMPONENTES = {
    "motor": ("9.18", MOTOR_MOD, MOTOR_NOVO, B140 / "comp-motor"),
    "shell": ("9.5.13", SHELL_MOD, SHELL_NOVO, B140 / "comp-shell"),
    "apps": ("9.3.35", APPS_MOD, APPS_NOVO, B140 / "comp-apps"),
    "desktop": ("9.4.30", DESKTOP_MOD, DESKTOP_NOVO,
                B140 / "comp-desktop"),
    "servicos": ("9.4.34", SERVICOS_MOD, SERVICOS_NOVO,
                 B140 / "comp-servicos"),
}
# prefixo de so-modo por componente (mecanismo da build139,
# mantido; nenhum prefixo nesta rodada por enquanto)
MODOS_PREFIXO = {}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def assinar(alvo: Path):
    subprocess.run(
        ["openssl", "pkeyutl", "-sign", "-inkey", str(CHAVE_PRIV),
         "-rawin", "-in", str(alvo),
         "-out", str(alvo) + ".sig"], check=True)
    subprocess.run(
        ["openssl", "pkeyutl", "-verify", "-pubin", "-inkey",
         str(CHAVE_PUB), "-rawin", "-in", str(alvo),
         "-sigfile", str(alvo) + ".sig"], check=True)


def gravar_manifesto(destino: Path, versao, anterior, componentes):
    manifesto = {
        "anterior": anterior,
        "componentes": componentes,
        "drivers": [],
        "versao": versao,
    }
    texto = json.dumps(manifesto, indent=1, sort_keys=True,
                       ensure_ascii=False) + "\n"
    destino.write_text(texto, encoding="utf-8")
    assinar(destino)
    return sha256(destino)


def normalizar(m: tarfile.TarInfo):
    """5.7 + 5.8: dono root:root e mtime fixo em todo membro."""
    m.uid = 0
    m.gid = 0
    m.uname = "root"
    m.gname = "root"
    m.mtime = MTIME_FIXO
    # membros copiados podem trazer pax_headers da base (mtime
    # fracionario, atime, ctime) que sobrescreveriam os campos
    # acima na escrita; limpa-los faz parte da normalizacao.
    for chave in ("mtime", "atime", "ctime"):
        m.pax_headers.pop(chave, None)
    return m


class TarGzReprodutivel:
    """tar.gz com cabecalho gzip de mtime 0 (5.8)."""

    def __enter__(self):
        self._bruto = open(self._destino, "wb")
        self._gz = gzip.GzipFile(filename="", mode="wb",
                                 fileobj=self._bruto, mtime=0)
        self._tar = tarfile.open(fileobj=self._gz, mode="w")
        return self._tar

    def __exit__(self, *exc):
        self._tar.close()
        self._gz.close()
        self._bruto.close()
        return False

    def __init__(self, destino: Path):
        self._destino = destino


def reconstruir(origem: Path, destino: Path, mods, novos,
                modos_prefixo=None):
    """Copia os membros do tarball base trocando os arquivos da
    staging (conteudo + modo da tabela), aplicando o modo do
    prefixo aos membros restantes do prefixo (so modo) e
    inserindo os novos apos o membro-irmao. Todo membro sai
    normalizado (5.7) e com mtime fixo (5.8). Devolve
    (mapa novo, mapa velho)."""
    velho = {}
    novo = {}
    prefixo, modo_prefixo = modos_prefixo or (None, None)
    with tarfile.open(origem) as tin:
        membros = tin.getmembers()
        nomes = {m.name for m in membros}
        for nome in mods:
            assert nome in nomes, ("arquivo alterado ausente na base", nome)
        for nome_n, (arq, modo, irmao) in novos.items():
            assert nome_n not in nomes, ("novo ja existe na base", nome_n)
            assert irmao in nomes, ("irmao do novo ausente na base", irmao)
        with TarGzReprodutivel(destino) as tout:
            for m in membros:
                dados = None
                if m.isfile():
                    dados = tin.extractfile(m).read()
                    velho[m.name] = (sha256_bytes(dados), m.mode)
                else:
                    velho[m.name] = (None, m.mode)
                if m.name in mods:
                    arq, modo = mods[m.name]
                    dados = arq.read_bytes()
                    m.mode = modo
                    m.size = len(dados)
                    novo[m.name] = (sha256_bytes(dados), modo)
                elif (prefixo and m.isfile()
                        and m.name.startswith(prefixo)):
                    m.mode = modo_prefixo
                    novo[m.name] = (velho[m.name][0], modo_prefixo)
                elif m.isfile():
                    novo[m.name] = velho[m.name]
                else:
                    novo[m.name] = (None, m.mode)
                normalizar(m)
                tout.addfile(m, io.BytesIO(dados)
                             if dados is not None else None)
                if m.name in [v[2] for v in novos.values()]:
                    for nome_n, (arq, modo, irmao) in novos.items():
                        if irmao != m.name:
                            continue
                        dados_n = arq.read_bytes()
                        info = tarfile.TarInfo(nome_n)
                        info.mode = modo
                        info.size = len(dados_n)
                        info.type = tarfile.REGTYPE
                        normalizar(info)
                        tout.addfile(info, io.BytesIO(dados_n))
                        novo[nome_n] = (sha256_bytes(dados_n), modo)
    return novo, velho


def guarda(nome, mapa_novo, mapa_velho, mods, novos,
           modos_prefixo=None):
    """GUARDA (padrao da build138/139): fora da tabela, sha e
    modo iguais aos da base; nos de so-modo (prefixo), sha
    igual e modo o do prefixo; na tabela, sha/modo da staging;
    todo .start executavel (0750)."""
    alterados = set(mods) | set(novos)
    prefixo, modo_prefixo = modos_prefixo or (None, None)
    for membro, (sha_n, modo_n) in mapa_novo.items():
        if membro.endswith(".start"):
            assert modo_n == 0o750, (nome, membro, oct(modo_n))
        if membro in alterados:
            continue
        sha_v, modo_v = mapa_velho[membro]
        if (prefixo and membro.startswith(prefixo)
                and sha_v is not None):
            assert sha_n == sha_v, (nome, membro, "conteudo mudou (so-modo)")
            assert modo_n == modo_prefixo, (nome, membro, "modo fora do prefixo")
            continue
        assert sha_n == sha_v, (nome, membro, "conteudo mudou fora da tabela")
        assert modo_n & 0o777 == modo_v & 0o777, (
            nome, membro, oct(modo_v), oct(modo_n))
    for membro, (arq_st, modo_tab) in list(mods.items()) + [
            (k, (v[0], v[1])) for k, v in novos.items()]:
        assert mapa_novo[membro] == (sha256(arq_st), modo_tab), (
            nome, membro, "nao confere com a staging/tabela")


def preparar_staging(tmp: Path, final: Path):
    """5.10: recusa se o destino final ja foi publicado; o tmp
    (nunca publicado) pode ser refeito."""
    if (final / "manifesto.json").exists():
        raise SystemExit(
            "RECUSA: %s ja existe (v32.5 ja montada/publicada); "
            "nada foi tocado." % (final / "manifesto.json"))
    if final.exists():
        raise SystemExit(
            "RECUSA: %s ja existe sem manifesto; estado ambiguo, "
            "nada foi tocado." % final)
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)


def finalizar_staging(tmp: Path, final: Path):
    """5.10: so renomeia depois de todas as guardas passarem,
    e confere de novo que o destino nao nasceu entretanto."""
    if (final / "manifesto.json").exists() or final.exists():
        raise SystemExit(
            "RECUSA ao renomear: %s ja existe; o pacote ficou "
            "em %s para inspecao." % (final, tmp))
    tmp.rename(final)


def validar_tabelas(base: Path, man_base, estrito_versao: bool):
    """Valida tabelas e stagings contra a base. Devolve a lista
    de avisos. Em modo estrito, divergencia de versao.txt
    aborta; no --check ela vira aviso (as frentes ainda podem
    nao ter atualizado o versao.txt da staging)."""
    avisos = []
    for nome, (versao, mods, novos, staging_dir) in COMPONENTES.items():
        entrada_base = man_base["componentes"][nome]
        with tarfile.open(base / entrada_base["arquivo"]) as tin:
            nomes = {m.name for m in tin.getmembers()}
        for membro, (arq, modo) in mods.items():
            assert membro in nomes, (nome, membro, "MOD ausente na base")
            assert arq.is_file(), (nome, membro, "staging ausente", arq)
        for membro, (arq, modo, irmao) in novos.items():
            assert membro not in nomes, (nome, membro, "NOVO ja esta na base")
            assert irmao in nomes, (nome, membro, "irmao ausente na base")
            assert arq.is_file(), (nome, membro, "staging ausente", arq)
        arq_v = staging_dir / "versao.txt"
        assert arq_v.is_file(), (nome, "versao.txt da staging ausente")
        conteudo = arq_v.read_text(encoding="utf-8").strip()
        if conteudo != versao:
            msg = ("%s: versao.txt da staging diz %r, esperado %r"
                   % (nome, conteudo, versao))
            if estrito_versao:
                raise SystemExit("RECUSA: " + msg)
            avisos.append(msg + " (a atualizar pela frente/coordenador)")
    return avisos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="so valida tabelas/staging e imprime o plano")
    args = ap.parse_args()

    base = OTA / "v32"
    final = OTA / "v32.5"
    tmp = OTA / "v32.5.tmp"

    man_base = json.loads((base / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(base / "manifesto.json") == ANT_V32, (
        "manifesto da base v32 nao confere com o hash publicado")
    print("base v32 ok: manifesto sha256", ANT_V32)

    avisos = validar_tabelas(base, man_base,
                             estrito_versao=not args.check)
    for a in avisos:
        print("AVISO:", a)

    if args.check:
        print("PLANO v32.5 (anterior = sha256 do manifesto v32):")
        for nome, (versao, mods, novos, staging_dir) in COMPONENTES.items():
            entrada_base = man_base["componentes"][nome]
            print(" %s: %s -> %s (base %s)" % (
                nome, entrada_base["versao"], versao,
                entrada_base["arquivo"]))
            for membro, (arq, modo) in sorted(mods.items()):
                print("   MOD  %s <- %s (modo %s)" % (
                    membro, arq.relative_to(B140), oct(modo)))
            for membro, (arq, modo, irmao) in sorted(novos.items()):
                print("   NOVO %s <- %s (modo %s, apos %s)" % (
                    membro, arq.relative_to(B140), oct(modo), irmao))
        print(" walk-link: manifesto-32.json/.sig byte-exatos da v32")
        print(" staging: %s -> renomeia para %s no fim" % (tmp, final))
        print(" publicado hoje:", (final / "manifesto.json").exists())
        print(" normalizacao 5.7: uid=gid=0, uname=gname=root em todos")
        print(" reprodutibilidade 5.8: gzip mtime=0, membros mtime=%d"
              % MTIME_FIXO)
        print("--check: nada foi escrito.")
        return

    preparar_staging(tmp, final)
    componentes = {}

    # walk link: o manifesto da v32, byte-exato
    shutil.copyfile(base / "manifesto.json", tmp / "manifesto-32.json")
    shutil.copyfile(base / "manifesto.json.sig",
                    tmp / "manifesto-32.json.sig")
    assert sha256(tmp / "manifesto-32.json") == ANT_V32

    # todos os componentes mudam nesta rodada: reconstruir os 5
    for nome, (versao, mods, novos, staging_dir) in COMPONENTES.items():
        entrada_base = man_base["componentes"][nome]
        arq = tmp / ("%s-%s.tar.gz" % (nome, versao))
        modos_prefixo = MODOS_PREFIXO.get(nome)
        mapa_novo, mapa_velho = reconstruir(
            base / entrada_base["arquivo"], arq, mods, novos,
            modos_prefixo)
        guarda(nome, mapa_novo, mapa_velho, mods, novos, modos_prefixo)
        componentes[nome] = {
            "arquivo": arq.name,
            "sha256": sha256(arq),
            "tamanho": arq.stat().st_size,
            "versao": versao,
        }
        print(nome, versao, componentes[nome]["sha256"],
              componentes[nome]["tamanho"], "(guarda ok)")

    soma = gravar_manifesto(tmp / "manifesto.json", 32.5, ANT_V32,
                            componentes)
    print("manifesto v32.5:", soma)

    finalizar_staging(tmp, final)
    print("staging em", final, "- NAO publicado (decisao do dono)")


if __name__ == "__main__":
    main()
