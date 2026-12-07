#!/usr/bin/env python3
"""build138-remoto: empacota a v31.5 (staging, NAO publica).

Rodada da sessao remota do servidor (relato do dono, 2026-12-07
21:48): apps nao abriam na sessao remota (tres causas: posse dos
logs do app-vigia, flag presa do fechar(), marca global de
pop-ups), o botao de desligar era morto na remota (privilegio:
energia.sh como usuario comum nao grava a trilha nem alcanca o
poweroff) e a barra flutuava (sessao-remota.sh nao lancava
barra_strut.py/popup_vigia.py). Correcoes na staging
build138-remoto (montar-staging.py), provadas no rig; o
RETESTE-315 pegou o app-vigia.sh a 750 (Permission denied
RC=126 na sessao remota) e a correcao 750->755, mesma excecao
provada do energia.sh, entrou na tabela de modos e foi
re-provada no RETESTE-315B.

Componentes novos: desktop 9.4.28 e servicos 9.4.32, montados
por COPIA DE MEMBROS dos tarballs publicados da v31 (todo o
resto byte-exato, inclusive metadados) com a sobreposicao dos
9 arquivos da staging nos modos finais da tabela do
montar-staging.py. Motor 9.17, shell 9.5.12 e apps 9.3.34
byte-exatos da v31.
Uso: python3 empacotar-v31.5.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B138 = RAIZ / "build138-remoto"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V31 = "23c7a9985c2dcba762c08ef4750ef58085c1b0f9b74194d9e3612fcaabf5d530"

# membro do tarball -> (arquivo da staging, modo final)
DESKTOP_MOD = {
    "./opt/propria/apps/desktop_sessao.propria": (
        B138 / "comp-desktop/opt/propria/apps/desktop_sessao.propria", 0o640),
    "./etc/propria/popup_vigia.py": (
        B138 / "comp-desktop/etc/propria/popup_vigia.py", 0o644),
    "./etc/propria/barra_strut.py": (
        B138 / "comp-desktop/etc/propria/barra_strut.py", 0o644),
}
SERVICOS_MOD = {
    "./opt/propria/sistema/energia.sh": (
        B138 / "comp-servicos/opt/propria/sistema/energia.sh", 0o755),
    "./opt/propria/sistema/app-vigia.sh": (
        B138 / "comp-servicos/opt/propria/sistema/app-vigia.sh", 0o755),
    "./opt/propria/sistema/server/sessao-remota.sh": (
        B138 / "comp-servicos/opt/propria/sistema/server/sessao-remota.sh", 0o750),
    "./opt/propria/sistema/server/servidor.sh": (
        B138 / "comp-servicos/opt/propria/sistema/server/servidor.sh", 0o750),
    "./etc/local.d/40-midia.start": (
        B138 / "comp-servicos/etc/local.d/40-midia.start", 0o750),
}
# arquivo novo (nao existe na v31): entra logo apos o membro-irmao
SERVICOS_NOVO = {
    "./opt/propria/sistema/energia-vigia.sh": (
        B138 / "comp-servicos/opt/propria/sistema/energia-vigia.sh", 0o750,
        "./opt/propria/sistema/energia.sh"),
}
NOVOS = {
    "desktop": ("9.4.28", DESKTOP_MOD, {}),
    "servicos": ("9.4.32", SERVICOS_MOD, SERVICOS_NOVO),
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


def reconstruir(origem: Path, destino: Path, mods, novos):
    """Copia os membros do tarball da v31 trocando so os arquivos
    da staging (conteudo + modo da tabela) e inserindo os novos.
    Devolve (mapa membro->(sha, modo) novo, mapa membro->(sha, modo)
    da v31) para a guarda conferir."""
    velho = {}
    novo = {}
    with tarfile.open(origem) as tin:
        membros = tin.getmembers()
        nomes = {m.name for m in membros}
        for nome in mods:
            assert nome in nomes, ("arquivo alterado ausente na v31", nome)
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
                elif m.isfile():
                    novo[m.name] = velho[m.name]
                else:
                    novo[m.name] = (None, m.mode)
                tout.addfile(m, __import__("io").BytesIO(dados)
                             if dados is not None else None)
                if m.name in [v[2] for v in novos.values()]:
                    # insere o(s) arquivo(s) novo(s) apos o irmao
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
                        tout.addfile(info, __import__("io").BytesIO(dados_n))
                        novo[nome_n] = (sha256_bytes(dados_n), modo)
    return novo, velho


def main():
    staging31 = OTA / "v31"
    man31 = json.loads((staging31 / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(staging31 / "manifesto.json") == ANT_V31
    componentes = {}

    staging = OTA / "v31.5"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # walk link: o manifesto da v31, byte-exato
    shutil.copyfile(staging31 / "manifesto.json", staging / "manifesto-31.json")
    shutil.copyfile(staging31 / "manifesto.json.sig", staging / "manifesto-31.json.sig")
    assert sha256(staging / "manifesto-31.json") == ANT_V31

    # componentes inalterados: byte-exatos da v31
    for nome in INTACTOS:
        entrada = man31["componentes"][nome]
        shutil.copyfile(staging31 / entrada["arquivo"], staging / entrada["arquivo"])
        assert sha256(staging / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
        print(nome, entrada["versao"], "byte-exato da v31")

    # componentes novos: copia de membros da v31 + sobreposicao
    for nome, (versao, mods, novos) in NOVOS.items():
        entrada31 = man31["componentes"][nome]
        arq = staging / ("%s-%s.tar.gz" % (nome, versao))
        mapa_novo, mapa_velho = reconstruir(
            staging31 / entrada31["arquivo"], arq, mods, novos)

        # GUARDA DE MODOS E CONTEUDO (herdada da build135,
        # adaptada): fora dos arquivos da tabela, todo membro
        # tem de sair com sha e modo IGUAIS aos da v31; nos da
        # tabela, o sha e o do arquivo da staging e o modo e o
        # da tabela; todo .start executavel (0750).
        alterados = set(mods) | set(novos)
        for membro, (sha_n, modo_n) in mapa_novo.items():
            if membro.endswith(".start"):
                assert modo_n == 0o750, (nome, membro, oct(modo_n))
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
        componentes[nome] = {
            "arquivo": arq.name,
            "sha256": sha256(arq),
            "tamanho": arq.stat().st_size,
            "versao": versao,
        }
        print(nome, versao, componentes[nome]["sha256"],
              componentes[nome]["tamanho"], "(guarda ok)")

    soma = gravar_manifesto(staging / "manifesto.json", 31.5, ANT_V31,
                            componentes)
    print("manifesto v31.5 sha256:", soma)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
