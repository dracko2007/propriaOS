#!/usr/bin/env python3
"""build130, segundo empacotamento: servicos 9.4.28.

O aceite no guest (fixture 44, servicos 9.4.27) achou a
regressao da build128 no item 2: "qual o maior animal da
savana africana" casou so o termo "maior" com o trechinho do
Manual da funcao maior(lista) e o "Nao sabe." do Qwen3-1.7B
saiu com a fonte espuria (o detector nao conhecia a forma
"nao sabe"). Correcoes no ia.py (ver trecho_relevante e
_ADMISSOES): cobertura no caminho do termo unico, piso de
idf nele, e "nao sabe"/"desconheco" nas admissoes.

Este script:
  * reconstroi SO o tarball de servicos (9.4.28) da arvore
    build130/comp-servicos e regenera o manifesto da v28 no
    staging github-ota/v28 (apps 9.3.25 e os byte-exatos da
    v27 ficam; o tarball 9.4.27 sai do staging);
  * gera a fixture 45 (anterior = fixture 44, 17f47574...):
    servicos 9.4.28 baixa no guest; os demais componentes com
    os rotulos REAIS (o guest ja os registra: apps 9.3.25,
    desktop 9.4.21, motor 9.14, shell 9.5.11) - o atualizador
    pula todos.
Uso: python3 empacotar-v28b.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B130 = RAIZ / "build130"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V27 = "8d13bc111e1775366ddafb573563f0b5ca8372a476bf376ab96d2b06fc073f6e"
ANT_FIX44 = "17f47574a91c4821aa1fd656b89802d5b754f05f8fc99ab79e58d5a7c06515d3"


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
    staging = OTA / "v28"
    man = json.loads((staging / "manifesto.json").read_text(encoding="utf-8"))
    componentes = man["componentes"]

    # servicos 9.4.28 da arvore corrigida
    velho = staging / componentes["servicos"]["arquivo"]
    arq = staging / "servicos-9.4.28.tar.gz"
    with tarfile.open(arq, "w:gz") as t:
        t.add(B130 / "comp-servicos", arcname=".")
    componentes["servicos"] = {
        "arquivo": arq.name,
        "sha256": sha256(arq),
        "tamanho": arq.stat().st_size,
        "versao": "9.4.28",
    }
    print("servicos 9.4.28", componentes["servicos"]["sha256"],
          componentes["servicos"]["tamanho"])
    if velho != arq and velho.exists():
        velho.unlink()
    soma = gravar_manifesto(staging / "manifesto.json", 28, ANT_V27,
                            componentes)
    print("manifesto v28 sha256:", soma)

    # ---------- fixture 45 ----------
    fx44 = B130 / "fixture-repo44"
    assert sha256(fx44 / "manifesto.json") == ANT_FIX44
    fx = B130 / "fixture-repo45"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    shutil.copyfile(fx44 / "manifesto.json", fx / "manifesto-44.json")
    shutil.copyfile(fx44 / "manifesto.json.sig", fx / "manifesto-44.json.sig")
    comp_fx = {}
    for nome, entrada in componentes.items():
        shutil.copyfile(staging / entrada["arquivo"], fx / entrada["arquivo"])
        comp_fx[nome] = entrada
    soma45 = gravar_manifesto(fx / "manifesto.json", 45, ANT_FIX44, comp_fx)
    print("fixture 45 sha256:", soma45)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
