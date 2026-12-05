#!/usr/bin/env python3
"""Empacota a OTA v25 da build126 (staging local, NAO publica) e o
repo fixture 27 para a prova no guest do rig.

v25 (github-ota/v25/):
  * tarballs motor-9.13, apps-9.3.22, servicos-9.4.24,
    desktop-9.4.14, shell-9.5.11 (das arvores build126/comp-*);
  * cada componente com "tamanho" (bytes) - a Frente 2 da
    shell 9.5.11 usa a soma como denominador do progresso;
  * walk link manifesto-24.json/.sig = copias byte-exatas do
    manifesto PUBLICADO v24 (github-ota/v24/manifesto.json);
  * manifesto.json (versao 25, anterior = sha256 da v24
    publicada) assinado Ed25519; assinatura conferida no fim.

fixture 27 (build126/fixture-repo/):
  * manifesto versao 27, anterior = sha256 da fixture 26
    (build125/fixture-repo/manifesto.json), mesmos 5
    componentes da v25; walk link manifesto-26.json/.sig =
    o par da fixture 26, byte-exato.
Uso: python3 empacotar-v25.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B126 = RAIZ / "build126"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANTERIOR = "1814ec7d5cbbcb40bb3eed3296bd47d02c1fcf2b2c25417168486fd634cb440f"
FIX26 = RAIZ / "build125/fixture-repo/manifesto.json"
ANT_FIX26 = "5f19d16651bbe69b33eeb0e86e603133e73f9d2390f192fd585bf9071f581203"

COMPONENTES = [
    ("motor", "9.13", B126 / "comp-motor"),
    ("apps", "9.3.22", B126 / "comp-apps"),
    ("servicos", "9.4.24", B126 / "comp-servicos"),
    ("desktop", "9.4.14", B126 / "comp-desktop"),
    ("shell", "9.5.11", B126 / "comp-shell"),
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def tarball(arvore: Path, destino: Path):
    with tarfile.open(destino, "w:gz") as t:
        t.add(arvore, arcname=".")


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
    man24 = OTA / "v24/manifesto.json"
    assert sha256(man24) == ANTERIOR, "v24 local nao bate com a publicada"
    assert sha256(FIX26) == ANT_FIX26, "fixture 26 local nao bate"

    staging = OTA / "v25"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    shutil.copyfile(man24, staging / "manifesto-24.json")
    shutil.copyfile(OTA / "v24/manifesto.json.sig",
                    staging / "manifesto-24.json.sig")
    assert sha256(staging / "manifesto-24.json") == ANTERIOR

    componentes = {}
    for nome, versao, arvore in COMPONENTES:
        arq = staging / ("%s-%s.tar.gz" % (nome, versao))
        tarball(arvore, arq)
        componentes[nome] = {
            "arquivo": arq.name,
            "sha256": sha256(arq),
            "tamanho": arq.stat().st_size,
            "versao": versao,
        }
        print("tarball", arq.name, componentes[nome]["sha256"],
              componentes[nome]["tamanho"])

    soma25 = gravar_manifesto(staging / "manifesto.json", 25,
                              ANTERIOR, componentes)
    print("manifesto v25 sha256:", soma25)

    fx = B126 / "fixture-repo"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    shutil.copyfile(FIX26, fx / "manifesto-26.json")
    shutil.copyfile(FIX26.with_suffix(".json.sig"),
                    fx / "manifesto-26.json.sig")
    assert sha256(fx / "manifesto-26.json") == ANT_FIX26
    for nome, versao, _ in COMPONENTES:
        shutil.copyfile(staging / componentes[nome]["arquivo"],
                        fx / componentes[nome]["arquivo"])
    soma27 = gravar_manifesto(fx / "manifesto.json", 27,
                              ANT_FIX26, componentes)
    print("fixture 27 sha256:", soma27)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
