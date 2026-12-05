#!/usr/bin/env python3
"""Reempacota a v27 da build129 apos a correcao do
interface-aplicar.sh (o papel de parede mora no
desktop-items-0.conf do PCManFM, nao no pcmanfm.conf -
descoberto no aceite) e gera a fixture 38.

v27 (github-ota/v27/): manifesto reassinado com o tarball
do desktop 9.4.21 reconstruido da arvore corrigida (mesma
versao, hash novo); anterior continua a v26 publicada.

fixture 38 (build129/fixture-repo38/):
  * manifesto versao 38, anterior = sha256 da fixture 37
    (394c8555..., a aplicada no guest);
  * walk link manifesto-37.json/.sig da fixture-repo37;
  * desktop com ROTULO SO de fixture 9.4.22 (o conteudo e a
    arvore real 9.4.21 corrigida; o rotulo real colidiria
    com o 9.4.21 ja instalado no guest e o atualizador
    pularia a correcao);
  * demais componentes com as entradas reais da v27.
Uso: python3 empacotar-v27b.py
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
ANT_FIX37 = "394c855584297a9b5e5e4d7649bd2c3c941cb2fd0fdc4bdeed44dd685dddb621"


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

    arq = staging / "desktop-9.4.21.tar.gz"
    with tarfile.open(arq, "w:gz") as t:
        t.add(B129 / "comp-desktop", arcname=".")
    componentes["desktop"] = {
        "arquivo": arq.name,
        "sha256": sha256(arq),
        "tamanho": arq.stat().st_size,
        "versao": "9.4.21",
    }
    print("desktop 9.4.21 (corrigido)", componentes["desktop"]["sha256"],
          componentes["desktop"]["tamanho"])
    soma = gravar_manifesto(staging / "manifesto.json", 27,
                            ANT_V26, componentes)
    print("manifesto v27 sha256:", soma)

    # ---------- fixture 38 ----------
    fx = B129 / "fixture-repo38"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    man37 = B129 / "fixture-repo37/manifesto.json"
    assert sha256(man37) == ANT_FIX37
    shutil.copyfile(man37, fx / "manifesto-37.json")
    shutil.copyfile(B129 / "fixture-repo37/manifesto.json.sig",
                    fx / "manifesto-37.json.sig")
    comp_fx = {}
    for nome, entrada in componentes.items():
        if nome == "desktop":
            arq_fx = fx / "desktop-9.4.22.tar.gz"
            shutil.copyfile(staging / entrada["arquivo"], arq_fx)
            comp_fx[nome] = {
                "arquivo": arq_fx.name,
                "sha256": entrada["sha256"],
                "tamanho": entrada["tamanho"],
                "versao": "9.4.22",
            }
        else:
            shutil.copyfile(staging / entrada["arquivo"],
                            fx / entrada["arquivo"])
            comp_fx[nome] = entrada
    soma38 = gravar_manifesto(fx / "manifesto.json", 38,
                              ANT_FIX37, comp_fx)
    print("fixture 38 sha256:", soma38)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
