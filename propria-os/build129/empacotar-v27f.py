#!/usr/bin/env python3
"""Reempacota a v27 da build129 apos a correcao da
Calculadora (a forma "se nao atual == \\"\\"" do pacote nao
abre na gramatica do motor atual - o "nao" liga mais forte
que o "=="; adaptado para "se atual != \\"\\"", equivalente)
e gera a fixture 42.

v27 (github-ota/v27/): tarball dos apps 9.3.24 reconstruido
com a Calculadora corrigida; manifesto reassinado.

fixture 42 (build129/fixture-repo42/):
  * manifesto versao 41, anterior = sha256 da fixture 40
    (b0ba1f10..., a aplicada no guest);
  * walk link manifesto-41.json/.sig da fixture-repo41;
  * apps com ROTULO SO de fixture 9.3.25 (conteudo real
    9.3.24 corrigido); motor rotulo 9.15 e desktop 9.4.22
    como nas fixtures anteriores (mesmos bytes);
  * demais componentes com as entradas reais da v27.
Uso: python3 empacotar-v27f.py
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
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V26 = "dc5549ec38b4d3b2b1839775e15fb21f6edf80d3f86f17ec0f3911183f0ee140"
ANT_FIX41 = "1235eaf31c102675d3d058ff0a25cad4b2e8d0e2619f70f43b3756af7acc64b5"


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
    staging = OTA / "v27"
    man = json.loads((staging / "manifesto.json").read_text(encoding="utf-8"))
    assert man["anterior"] == ANT_V26
    componentes = man["componentes"]

    arq = staging / "apps-9.3.24.tar.gz"
    with tarfile.open(arq, "w:gz") as t:
        t.add(B129 / "comp-apps", arcname=".")
    componentes["apps"] = {
        "arquivo": arq.name,
        "sha256": sha256(arq),
        "tamanho": arq.stat().st_size,
        "versao": "9.3.24",
    }
    print("apps 9.3.24 (corrigido)", componentes["apps"]["sha256"],
          componentes["apps"]["tamanho"])
    soma = gravar_manifesto(staging / "manifesto.json", 27,
                            ANT_V26, componentes)
    print("manifesto v27 sha256:", soma)

    # ---------- fixture 42 ----------
    fx = B129 / "fixture-repo42"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    man41 = B129 / "fixture-repo41/manifesto.json"
    assert sha256(man41) == ANT_FIX41
    shutil.copyfile(man41, fx / "manifesto-41.json")
    shutil.copyfile(B129 / "fixture-repo41/manifesto.json.sig",
                    fx / "manifesto-41.json.sig")
    rotulos = {"apps": "9.3.26", "motor": "9.15", "desktop": "9.4.22"}
    comp_fx = {}
    for nome, entrada in componentes.items():
        if nome in rotulos:
            arq_fx = fx / f"{nome}-{rotulos[nome]}.tar.gz"
            shutil.copyfile(staging / entrada["arquivo"], arq_fx)
            comp_fx[nome] = {
                "arquivo": arq_fx.name,
                "sha256": entrada["sha256"],
                "tamanho": entrada["tamanho"],
                "versao": rotulos[nome],
            }
        else:
            shutil.copyfile(staging / entrada["arquivo"],
                            fx / entrada["arquivo"])
            comp_fx[nome] = entrada
    soma42 = gravar_manifesto(fx / "manifesto.json", 42,
                              ANT_FIX41, comp_fx)
    print("fixture 42 sha256:", soma42)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
