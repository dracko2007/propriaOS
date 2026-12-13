#!/usr/bin/env python3
"""build141-correcoes: empacota a v33 (staging, NAO publica).

Filho do empacotar-v32.5.py da build140: mesmas guardas,
mesma normalizacao (uid=gid=0, uname=gname=root), mesma
reprodutibilidade (gzip mtime=0, membros mtime=0) e o mesmo
staging seguro (github-ota/v33.tmp/ -> renomeia no fim;
RECUSA se github-ota/v33/manifesto.json ja existir).

Cadeia: base = v32.5 publicada (github-ota/v32.5/, manifesto
sha256 e580d0c2baf6a75e38f578d39ebcade66ce56fd27cbf826722
989984a42cce23). O walk-link manifesto-33.json/.sig e a
copia byte-exata do manifesto da v32.5. O manifesto novo
traz "versao": 33 e "anterior" = sha256 do manifesto da
v32.5 (o atualizador descobre 33 a partir da 32.5: v+0.5).

Componentes desta rodada (so DOIS mudam):
  apps 9.3.36 (ia_conversa.propria corrigido + o
    instalar-modelo.sh novo viajando NESTE componente -
    decisao registrada nas NOTAS-141: a correcao do
    progresso e um par app+script e tem de pousar atomica;
    o servicos nao tem outra mudanca e republicar os seus
    ~372 MB por um script de 4 KB nao se justifica)
  desktop 9.4.31 (a linha do fundo dos slots Luna removida)
motor 9.18, shell 9.5.13 e servicos 9.4.34 NAO mudam: os
tarballs sao copiados byte a byte da base e as entradas do
manifesto sao herdadas (sha conferido).

PUBLICACAO (fluxo do dono, com o helper gh_ota.py):
  1. probe; 2. get-release; 3. walk-link manifesto-32.5;
  4. tarballs apps e desktop (os demais ja estao na release
     com o mesmo nome/tamanho - o publish os pula);
  5. manifesto.json/.sig POR ULTIMO; 6. conferir.

Uso:
  python3 empacotar-v33.py --check
  python3 empacotar-v33.py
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
B142 = RAIZ / "build142"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V33 = ("39836ad8380d571d530e09c6be6fff285aedc39018baf23df252064fc"
            "283f309")
MTIME_FIXO = 0

# desktop 9.4.32 (staging: comp-desktop/)
DESKTOP_MOD = {
    "./versao.txt": (B142 / "comp-desktop/versao.txt", 0o640),
    "./opt/propria/apps/desktop_sessao.propria": (
        B142 / "comp-desktop/opt/propria/apps/desktop_sessao.propria", 0o640),
    "./etc/propria/xinitrc": (
        B142 / "comp-desktop/etc/propria/xinitrc", 0o750),
}
DESKTOP_NOVO = {}

# servicos 9.4.35 (staging: comp-servicos/)
_starts = ["00-dados", "03-expandir", "05-usuarios", "10-firewall",
           "15-dns", "20-torrent", "30-ftp", "40-midia", "50-webui",
           "60-samba", "70-vpn", "80-ssh", "90-desktop"]
SERVICOS_MOD = {
    "./versao.txt": (B142 / "comp-servicos/versao.txt", 0o640),
    "./opt/propria/sistema/ota/aplicar.py": (
        B142 / "comp-servicos/opt/propria/sistema/ota/aplicar.py", 0o640),
    "./opt/propria/sistema/ota/componentes.py": (
        B142 / "comp-servicos/opt/propria/sistema/ota/componentes.py", 0o640),
    "./opt/propria/sistema/ia/instalar-modelo.sh": (
        B142 / "comp-servicos/opt/propria/sistema/ia/instalar-modelo.sh", 0o750),
}
for _s in _starts:
    SERVICOS_MOD["./etc/local.d/%s.start" % _s] = (
        B142 / ("comp-servicos/etc/local.d/%s.start" % _s), 0o750)
SERVICOS_NOVO = {
    "./opt/propria/sistema/marca-boot.sh": (
        B142 / "comp-servicos/opt/propria/sistema/marca-boot.sh",
        0o750, "./opt/propria/sistema/energia.sh"),
}

# nome -> (versao nova, MOD, NOVO, pasta da staging)
RECONSTRUIR = {
    "desktop": ("9.4.32", DESKTOP_MOD, DESKTOP_NOVO, B142 / "comp-desktop"),
    "servicos": ("9.4.35", SERVICOS_MOD, SERVICOS_NOVO, B142 / "comp-servicos"),
}
# componentes herdados sem mudanca (copia byte-exata)
HERDADOS = ("motor", "shell", "apps")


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
    m.uid = 0
    m.gid = 0
    m.uname = "root"
    m.gname = "root"
    m.mtime = MTIME_FIXO
    for chave in ("mtime", "atime", "ctime"):
        m.pax_headers.pop(chave, None)
    return m


class TarGzReprodutivel:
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


def reconstruir(origem: Path, destino: Path, mods, novos):
    velho = {}
    novo = {}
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


def guarda(nome, mapa_novo, mapa_velho, mods, novos):
    alterados = set(mods) | set(novos)
    for membro, (sha_n, modo_n) in mapa_novo.items():
        if membro in alterados:
            continue
        sha_v, modo_v = mapa_velho[membro]
        assert sha_n == sha_v, (nome, membro, "conteudo mudou fora da tabela")
        assert modo_n & 0o777 == modo_v & 0o777, (
            nome, membro, oct(modo_v), oct(modo_n))
    for membro, (arq_st, modo_tab) in list(mods.items()) + [
            (k, (v[0], v[1])) for k, v in novos.items()]:
        assert mapa_novo[membro] == (sha256(arq_st), modo_tab), (
            nome, membro, "nao confere com a staging/tabela")


def preparar_staging(tmp: Path, final: Path):
    if (final / "manifesto.json").exists():
        raise SystemExit(
            "RECUSA: %s ja existe (v33.5 ja montada/publicada); "
            "nada foi tocado." % (final / "manifesto.json"))
    if final.exists():
        raise SystemExit(
            "RECUSA: %s ja existe sem manifesto; estado ambiguo, "
            "nada foi tocado." % final)
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)


def finalizar_staging(tmp: Path, final: Path):
    if (final / "manifesto.json").exists() or final.exists():
        raise SystemExit(
            "RECUSA ao renomear: %s ja existe; o pacote ficou "
            "em %s para inspecao." % (final, tmp))
    tmp.rename(final)


def validar_tabelas(base: Path, man_base, estrito_versao: bool):
    avisos = []
    for nome, (versao, mods, novos, staging_dir) in RECONSTRUIR.items():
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
            avisos.append(msg)
    return avisos


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true",
                    help="so valida tabelas/staging e imprime o plano")
    args = ap.parse_args()

    base = OTA / "v33"
    final = OTA / "v33.5"
    tmp = OTA / "v33.5.tmp"

    man_base = json.loads((base / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(base / "manifesto.json") == ANT_V33, (
        "manifesto da base v33 nao confere com o hash publicado")
    print("base v33 ok: manifesto sha256", ANT_V33)

    avisos = validar_tabelas(base, man_base,
                             estrito_versao=not args.check)
    for a in avisos:
        print("AVISO:", a)

    if args.check:
        print("PLANO v33.5 (anterior = sha256 do manifesto v33):")
        for nome, (versao, mods, novos, staging_dir) in RECONSTRUIR.items():
            entrada_base = man_base["componentes"][nome]
            print(" %s: %s -> %s (base %s)" % (
                nome, entrada_base["versao"], versao,
                entrada_base["arquivo"]))
            for membro, (arq, modo) in sorted(mods.items()):
                print("   MOD  %s <- %s (modo %s)" % (
                    membro, arq.relative_to(B142), oct(modo)))
            for membro, (arq, modo, irmao) in sorted(novos.items()):
                print("   NOVO %s <- %s (modo %s, apos %s)" % (
                    membro, arq.relative_to(B142), oct(modo), irmao))
        for nome in HERDADOS:
            e = man_base["componentes"][nome]
            print(" %s: herdado %s (%s, copia byte-exata)" % (
                nome, e["versao"], e["arquivo"]))
        print(" walk-link: manifesto-33.json/.sig byte-exatos da v33")
        print(" staging: %s -> renomeia para %s no fim" % (tmp, final))
        print(" publicado hoje:", (final / "manifesto.json").exists())
        print("--check: nada foi escrito.")
        return

    preparar_staging(tmp, final)
    componentes = {}

    # walk link: o manifesto da v32.5, byte-exato
    shutil.copyfile(base / "manifesto.json", tmp / "manifesto-33.json")
    shutil.copyfile(base / "manifesto.json.sig",
                    tmp / "manifesto-33.json.sig")
    assert sha256(tmp / "manifesto-33.json") == ANT_V33

    # herdados: copia byte-exata + entrada herdada (sha conferido)
    for nome in HERDADOS:
        entrada_base = man_base["componentes"][nome]
        shutil.copyfile(base / entrada_base["arquivo"],
                        tmp / entrada_base["arquivo"])
        assert sha256(tmp / entrada_base["arquivo"]) == entrada_base["sha256"]
        componentes[nome] = dict(entrada_base)
        print(nome, entrada_base["versao"], "herdado (copia byte-exata ok)")

    # reconstruidos: apps e desktop
    for nome, (versao, mods, novos, staging_dir) in RECONSTRUIR.items():
        entrada_base = man_base["componentes"][nome]
        arq = tmp / ("%s-%s.tar.gz" % (nome, versao))
        mapa_novo, mapa_velho = reconstruir(
            base / entrada_base["arquivo"], arq, mods, novos)
        guarda(nome, mapa_novo, mapa_velho, mods, novos)
        componentes[nome] = {
            "arquivo": arq.name,
            "sha256": sha256(arq),
            "tamanho": arq.stat().st_size,
            "versao": versao,
        }
        print(nome, versao, componentes[nome]["sha256"],
              componentes[nome]["tamanho"], "(guarda ok)")

    soma = gravar_manifesto(tmp / "manifesto.json", 33.5, ANT_V33,
                            componentes)
    print("manifesto v33.5:", soma)

    finalizar_staging(tmp, final)
    print("staging em", final, "- pronto para publicar")


if __name__ == "__main__":
    main()
