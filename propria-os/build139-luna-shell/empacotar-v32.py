#!/usr/bin/env python3
"""build139-luna-shell: empacota a v32 (staging, NAO publica).

Rodada do relato do dono de 2026-12-08 21:57/21:59 (foto do
hardware real, sessao em modo Luna): DUAS barras (a Propria
emoldurada como janela comum + a barra do IceWM visivel) e o
Desligar do menu que nao desliga na sessao local.

Frente A (casca): a causa documental esta nos MODOS de
/etc/icewm no componente desktop (640 root, diretorios 2750):
o icewm de sessao de usuario comum (a remota) nao le a config
e sobe com os padroes (barra dele visivel, barra Propria
emoldurada) - medido no rig da build138 (S3) e igual a foto.
Correcao em camadas:
  - desktop 9.4.29: /etc/icewm viaja 644 (so modo, conteudo
    byte-exato); xinitrc e interface-aplicar.sh ganham, no
    ramo Luna, a imposicao da casca pelo novo
    /etc/propria/icewm-casca.sh (reescreve ShowTaskBar=0 e
    cia., confere as regras PropriaBarra no winoptions);
    barra_strut.py ganha o diagnostico da moldura no log.
  - servicos 9.4.33: a guarda de permissoes do 40-midia.start
    (build120) passa a alcancar /etc/icewm (arquivos o+r,
    diretorios o+x) a cada boot.
Frente B (energia local): [a preencher apos o rig - a staging
do desktop herda da build138 as 15 fechar_* robustas e o
tentar do tique; se o rig mostrar outra quebra, ela entra
aqui e na tabela.]

Componentes novos: desktop 9.4.29 e servicos 9.4.33, por
COPIA DE MEMBROS dos tarballs publicados da v31.5 com a
sobreposicao da staging build139-luna-shell. Motor 9.17,
shell 9.5.12 e apps 9.3.34 byte-exatos da v31.5.
Uso: python3 empacotar-v32.py
"""
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B139 = RAIZ / "build139-luna-shell"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V315 = "74a15471f86e43ba6a7a15ad7dc1767b3c0bf4b16149d3518e89b2a1fe05671a"

# membro do tarball -> (arquivo da staging, modo final)
DESKTOP_MOD = {
    "./etc/propria/xinitrc": (
        B139 / "comp-desktop/etc/propria/xinitrc", 0o750),
    "./etc/propria/interface-aplicar.sh": (
        B139 / "comp-desktop/etc/propria/interface-aplicar.sh", 0o755),
    "./etc/propria/barra_strut.py": (
        B139 / "comp-desktop/etc/propria/barra_strut.py", 0o644),
}
# arquivo novo (nao existe na v31.5): entra apos o membro-irmao
DESKTOP_NOVO = {
    "./etc/propria/icewm-casca.sh": (
        B139 / "comp-desktop/etc/propria/icewm-casca.sh", 0o644,
        "./etc/propria/interface-aplicar.sh"),
}
# so MODO (conteudo byte-exato do tarball base): a config do
# IceWM passa a ser legivel por qualquer sessao (640 -> 644).
DESKTOP_MODOS_PREFIXO = ("./etc/icewm/", 0o644)

SERVICOS_MOD = {
    "./etc/local.d/40-midia.start": (
        B139 / "comp-servicos/etc/local.d/40-midia.start", 0o750),
}
SERVICOS_NOVO = {}

NOVOS = {
    "desktop": ("9.4.29", DESKTOP_MOD, DESKTOP_NOVO),
    "servicos": ("9.4.33", SERVICOS_MOD, SERVICOS_NOVO),
}
INTACTOS = ("motor", "shell", "apps")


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


def reconstruir(origem: Path, destino: Path, mods, novos,
                modos_prefixo=None):
    """Copia os membros do tarball base trocando os arquivos da
    staging (conteudo + modo da tabela), aplicando o modo do
    prefixo aos membros restantes do prefixo (so modo) e
    inserindo os novos. Devolve (mapa novo, mapa velho)."""
    velho = {}
    novo = {}
    prefixo, modo_prefixo = modos_prefixo or (None, None)
    with tarfile.open(origem) as tin:
        membros = tin.getmembers()
        nomes = {m.name for m in membros}
        for nome in mods:
            assert nome in nomes, ("arquivo alterado ausente na base", nome)
        with tarfile.open(destino, "w:gz") as tout:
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
                        info.mtime = int(arq.stat().st_mtime)
                        info.uid, info.gid = m.uid, m.gid
                        info.uname, info.gname = m.uname, m.gname
                        info.type = tarfile.REGTYPE
                        tout.addfile(info, io.BytesIO(dados_n))
                        novo[nome_n] = (sha256_bytes(dados_n), modo)
    return novo, velho


def main():
    base = OTA / "v31.5"
    man_base = json.loads((base / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(base / "manifesto.json") == ANT_V315
    componentes = {}

    staging = OTA / "v32"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # walk link: o manifesto da v31.5, byte-exato
    shutil.copyfile(base / "manifesto.json", staging / "manifesto-31.5.json")
    shutil.copyfile(base / "manifesto.json.sig",
                    staging / "manifesto-31.5.json.sig")
    assert sha256(staging / "manifesto-31.5.json") == ANT_V315

    # componentes inalterados: byte-exatos da v31.5
    for nome in INTACTOS:
        entrada = man_base["componentes"][nome]
        shutil.copyfile(base / entrada["arquivo"], staging / entrada["arquivo"])
        assert sha256(staging / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
        print(nome, entrada["versao"], "byte-exato da v31.5")

    # componentes novos: copia de membros da base + sobreposicao
    for nome, (versao, mods, novos) in NOVOS.items():
        entrada_base = man_base["componentes"][nome]
        arq = staging / ("%s-%s.tar.gz" % (nome, versao))
        modos_prefixo = DESKTOP_MODOS_PREFIXO if nome == "desktop" else None
        mapa_novo, mapa_velho = reconstruir(
            base / entrada_base["arquivo"], arq, mods, novos,
            modos_prefixo)

        # GUARDA (padrao da build138): fora da tabela, sha e modo
        # iguais aos da base; nos de so-modo (prefixo), sha igual
        # e modo o do prefixo; na tabela, sha/modo da staging;
        # todo .start executavel (0750).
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
        componentes[nome] = {
            "arquivo": arq.name,
            "sha256": sha256(arq),
            "tamanho": arq.stat().st_size,
            "versao": versao,
        }
        print(nome, versao, componentes[nome]["sha256"],
              componentes[nome]["tamanho"], "(guarda ok)")

    soma = gravar_manifesto(staging / "manifesto.json", 32, ANT_V315,
                            componentes)
    print("manifesto v32:", soma)
    print("staging em", staging, "- NAO publicado (decisao do dono)")


if __name__ == "__main__":
    main()
