#!/usr/bin/env python3
"""build131 (correcoes do aceite): reemite a v28.5 e gera a
fixture 47.

Correcoes pos-fixture-46 (achadas no guest):
  - desktop 9.4.23: abrir_menu_luna buscava icone_de
    ["pc:documentos"] ANTES do desvio - a chave nao existe
    e a sessao caia (pacote de crash 2026-12-06_005701);
    interface-aplicar: Meu Computador abre o Gestor
    (arquivos.propria) e a Lixeira a pasta real Trash/files
    (computer:/// e trash:/// nao funcionam nesta imagem).
  - apps 9.3.27: o aviso "modelo nao subiu" encurtado
    (a 2a linha encostava no botao [Tentar de novo]).
Servicos 9.4.29 intocado.

  * staging github-ota/v28.5 refeito (walk link v28
    byte-exato; anterior = v28 eec8025e...);
  * fixture 47 (anterior = fixture 46, 7af4c732...): so
    desktop e apps sao novos; servicos/motor/shell sao os
    arquivos byte-exatos da fixture 46.
Uso: python3 empacotar-v28.5b.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B131 = RAIZ / "build131"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V28 = "eec8025e7f244234ce2eb16162ca57820345fa653325d39772e8672f814f9be4"
ANT_FIX46 = "7af4c732ab0cc11f8124d9414ba0b4ff5b14aa1808ece9f0be9c5e99246667ab"

NOVOS = {
    "desktop": (B131 / "comp-desktop", "9.4.23"),
    "servicos": (B131 / "comp-servicos", "9.4.29"),
    "apps": (B131 / "comp-apps", "9.3.27"),
}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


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


def montar_tar(arvore: Path, destino: Path):
    with tarfile.open(destino, "w:gz") as t:
        t.add(arvore, arcname=".")


def main():
    staging28 = OTA / "v28"
    man28 = json.loads((staging28 / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(staging28 / "manifesto.json") == ANT_V28
    componentes = {}

    staging = OTA / "v28.5"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    shutil.copyfile(staging28 / "manifesto.json", staging / "manifesto-28.json")
    shutil.copyfile(staging28 / "manifesto.json.sig", staging / "manifesto-28.json.sig")
    assert sha256(staging / "manifesto-28.json") == ANT_V28

    for nome in ("motor", "shell"):
        entrada = man28["componentes"][nome]
        shutil.copyfile(staging28 / entrada["arquivo"], staging / entrada["arquivo"])
        assert sha256(staging / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
        print(nome, entrada["versao"], "byte-exato da v28")

    for nome, (arvore, versao) in NOVOS.items():
        arq = staging / ("%s-%s.tar.gz" % (nome, versao))
        montar_tar(arvore, arq)
        componentes[nome] = {
            "arquivo": arq.name,
            "sha256": sha256(arq),
            "tamanho": arq.stat().st_size,
            "versao": versao,
        }
        print(nome, versao, componentes[nome]["sha256"],
              componentes[nome]["tamanho"])

    soma = gravar_manifesto(staging / "manifesto.json", 28.5, ANT_V28,
                            componentes)
    print("manifesto v28.5 sha256:", soma)

    # ---------- fixture 47 ----------
    fx46 = B131 / "fixture-repo46"
    assert sha256(fx46 / "manifesto.json") == ANT_FIX46
    man46 = json.loads((fx46 / "manifesto.json").read_text(encoding="utf-8"))
    fx = B131 / "fixture-repo47"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    shutil.copyfile(fx46 / "manifesto.json", fx / "manifesto-46.json")
    shutil.copyfile(fx46 / "manifesto.json.sig", fx / "manifesto-46.json.sig")
    comp_fx = {}
    for nome, entrada in man46["componentes"].items():
        if nome in ("desktop", "apps"):
            entrada = componentes[nome]
        shutil.copyfile(fx46 / entrada["arquivo"]
                        if nome not in ("desktop", "apps")
                        else staging / entrada["arquivo"],
                        fx / entrada["arquivo"])
        comp_fx[nome] = entrada
        print("fixture:", nome, entrada["versao"], entrada["arquivo"])
    soma47 = gravar_manifesto(fx / "manifesto.json", 47, ANT_FIX46,
                              comp_fx)
    print("fixture 47 sha256:", soma47)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
