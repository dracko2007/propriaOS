#!/usr/bin/env python3
"""Empacota a v28 da build130 (IA: biblioteca Obsidian + analista omp)
e gera a fixture 44.

v28 (github-ota/v28/):
  * servicos 9.4.27 (ia.py: vault dados/Notas, indice v3 com mapa e
    expansao por [[links]], comandos biblioteca/guardar-nota/
    resumir-nota/aplicar-resumo) - tarball novo da arvore build130;
  * apps 9.3.25 (ia_conversa: telas Biblioteca/Guardar/Resumo) -
    tarball novo da arvore build130;
  * motor 9.14, shell 9.5.11, desktop 9.4.21: byte-exatos da v27;
  * walk link manifesto-27.json/.sig byte-exato do staging v27;
  * manifesto versao 28, anterior = sha256 da v27 publicada
    (8d13bc11...), assinado e verificado.

fixture 44 (build130/fixture-repo44/):
  * manifesto versao 44, anterior = sha256 da fixture 43
    (1ddee054..., a aplicada no guest);
  * walk link manifesto-43.json/.sig da fixture-repo43 (build129);
  * servicos entra com o rotulo real 9.4.27 (o guest tem 9.4.26:
    baixa); apps entra com rotulo de fixture 9.3.27 e o conteudo
    real 9.3.25 (o guest acredita ter 9.3.26 da fixture 43);
  * desktop/motor/shell com as entradas da fixture 43 (mesmo
    conteudo e mesmo rotulo: o atualizador pula).
Uso: python3 empacotar-v28.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B129 = RAIZ / "build129"
B130 = RAIZ / "build130"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V27 = "8d13bc111e1775366ddafb573563f0b5ca8372a476bf376ab96d2b06fc073f6e"
ANT_FIX43 = "1ddee054066962b208071a1ab2952602bf2bf41fbd84ef8217038fc24a2b1254"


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


def main():
    staging27 = OTA / "v27"
    man27 = json.loads((staging27 / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(staging27 / "manifesto.json") == ANT_V27
    comp27 = man27["componentes"]

    staging = OTA / "v28"
    staging.mkdir(parents=True, exist_ok=True)
    # walk link da v27, byte-exato
    shutil.copyfile(staging27 / "manifesto.json", staging / "manifesto-27.json")
    shutil.copyfile(staging27 / "manifesto.json.sig", staging / "manifesto-27.json.sig")

    componentes = {}
    # inalterados: os tarballs da v27, byte-exatos
    for nome in ("motor", "shell", "desktop"):
        entrada = comp27[nome]
        shutil.copyfile(staging27 / entrada["arquivo"], staging / entrada["arquivo"])
        componentes[nome] = entrada
    # novos: servicos 9.4.27 e apps 9.3.25 das arvores da build130
    for nome, arvore, versao in (
            ("servicos", B130 / "comp-servicos", "9.4.27"),
            ("apps", B130 / "comp-apps", "9.3.25")):
        arq = staging / ("%s-%s.tar.gz" % (nome, versao))
        with tarfile.open(arq, "w:gz") as t:
            t.add(arvore, arcname=".")
        componentes[nome] = {
            "arquivo": arq.name,
            "sha256": sha256(arq),
            "tamanho": arq.stat().st_size,
            "versao": versao,
        }
        print(nome, versao, componentes[nome]["sha256"], componentes[nome]["tamanho"])

    soma = gravar_manifesto(staging / "manifesto.json", 28, ANT_V27, componentes)
    print("manifesto v28 sha256:", soma)

    # ---------- fixture 44 ----------
    fx43 = B129 / "fixture-repo43"
    assert sha256(fx43 / "manifesto.json") == ANT_FIX43
    man43 = json.loads((fx43 / "manifesto.json").read_text(encoding="utf-8"))
    fx = B130 / "fixture-repo44"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    shutil.copyfile(fx43 / "manifesto.json", fx / "manifesto-43.json")
    shutil.copyfile(fx43 / "manifesto.json.sig", fx / "manifesto-43.json.sig")
    comp_fx = {}
    # inalterados na fixture: as entradas da fixture 43 (rotulo e bytes)
    for nome in ("desktop", "motor", "shell"):
        entrada = man43["componentes"][nome]
        shutil.copyfile(fx43 / entrada["arquivo"], fx / entrada["arquivo"])
        comp_fx[nome] = entrada
    # servicos: conteudo e rotulo reais da v28 (o guest tem 9.4.26)
    entrada = componentes["servicos"]
    shutil.copyfile(staging / entrada["arquivo"], fx / entrada["arquivo"])
    comp_fx["servicos"] = entrada
    # apps: conteudo real 9.3.25 com rotulo de fixture 9.3.27
    # (o guest acredita ter 9.3.26, da fixture 43)
    arq_apps = fx / "apps-9.3.27.tar.gz"
    shutil.copyfile(staging / componentes["apps"]["arquivo"], arq_apps)
    comp_fx["apps"] = {
        "arquivo": arq_apps.name,
        "sha256": componentes["apps"]["sha256"],
        "tamanho": componentes["apps"]["tamanho"],
        "versao": "9.3.27",
    }
    soma44 = gravar_manifesto(fx / "manifesto.json", 44, ANT_FIX43, comp_fx)
    print("fixture 44 sha256:", soma44)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
