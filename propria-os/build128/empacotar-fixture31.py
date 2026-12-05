#!/usr/bin/env python3
"""Fixture 31 (build128): reancora o guest na v25.5 REAL publicada.

O guest esta com a fixture 30 (rotulos de fixture: apps 9.3.24,
servicos 9.4.26). Esta fixture encadeia na 30 mas os componentes
sao as entradas EXATAS do manifesto publicado da v25.5
(github-ota/v25.5/manifesto.json, sha a387649e...) com os tarballs
reais do staging: apps 9.3.23, desktop 9.4.16, motor 9.13,
servicos 9.4.25, shell 9.5.11. Aplicada, o conteudo do guest fica
byte-identico ao da v25.5 publicada.
Uso: python3 empacotar-fixture31.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B127 = RAIZ / "build127"
B128 = RAIZ / "build128"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"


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


def main():
    man30 = B127 / "fixture-repo30/manifesto.json"
    ant30 = sha256(man30)
    print("fixture 30 sha256:", ant30)
    assert ant30.startswith("8b3894b1"), "fixture 30 nao bate com o diario"

    man255 = json.loads((OTA / "v25.5/manifesto.json")
                        .read_text(encoding="utf-8"))
    assert sha256(OTA / "v25.5/manifesto.json") == \
        "a387649e69384cdd643d685ff704f6b3a335e345a9a5514636ec95895817748f"
    comp = man255["componentes"]
    for nome, ent in comp.items():
        tb = OTA / "v25.5" / ent["arquivo"]
        assert tb.exists(), tb
        assert sha256(tb) == ent["sha256"], nome
        assert tb.stat().st_size == ent["tamanho"], nome

    fx = B128 / "fixture-repo31"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    shutil.copyfile(man30, fx / "manifesto-30.json")
    shutil.copyfile(B127 / "fixture-repo30/manifesto.json.sig",
                    fx / "manifesto-30.json.sig")
    for ent in comp.values():
        shutil.copyfile(OTA / "v25.5" / ent["arquivo"],
                        fx / ent["arquivo"])

    manifesto = {
        "anterior": ant30,
        "componentes": comp,
        "drivers": [],
        "versao": 31,
    }
    texto = json.dumps(manifesto, indent=1, sort_keys=True,
                       ensure_ascii=False) + "\n"
    alvo = fx / "manifesto.json"
    alvo.write_text(texto, encoding="utf-8")
    assinar(alvo)
    print("fixture 31 sha256:", sha256(alvo))
    print("componentes:", {k: v["versao"] for k, v in comp.items()})
    print("assinatura verificada com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
