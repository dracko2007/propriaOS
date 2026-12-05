#!/usr/bin/env python3
"""Monta o repo fixture da build125 no HOST do rig (prova OTA).

O guest esta na fixture 25 da build124 (manifesto
053153e8...). Este script cria, em
~/propria-aceite/b125/repo-fixture/ (no host, via ssh/stdin
NAO - ele roda AQUI e imprime os arquivos em base64? Nao:
ele monta a pasta local build125/fixture-repo/ e o operador
a copia para o host), um repo com:
  * manifesto.json versao 26, anterior = 053153e8...,
    componentes = os tarballs da v24 (motor 9.12, apps
    9.3.21, servicos 9.4.23, desktop 9.4.13) + shell herdado
    da fixture 25; assinado com a mesma chave;
  * walk link manifesto-25.json/.sig = o par da fixture 25
    (build124/pacote25), byte-exato;
  * os quatro tarballs copiados do staging github-ota/v24.
Uso: python3 empacotar-fixture.py   (depois do empacotar-v24)
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B125 = RAIZ / "build125"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT25 = "053153e89b89b5c22040aaf046ccffcd289679e4ad81b4583d0e8e8e4a66f945"
FIX25 = RAIZ / "build124/pacote25/manifesto.json"
STAGING = RAIZ / "github-ota/v24"
SAIDA = B125 / "fixture-repo"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def main():
    assert sha256(FIX25) == ANT25
    man24 = json.loads((STAGING / "manifesto.json").read_text("utf-8"))
    man25 = json.loads(FIX25.read_text("utf-8"))
    if SAIDA.exists():
        shutil.rmtree(SAIDA)
    SAIDA.mkdir(parents=True)
    shutil.copyfile(FIX25, SAIDA / "manifesto-25.json")
    shutil.copyfile(FIX25.with_suffix(".json.sig"),
                    SAIDA / "manifesto-25.json.sig")
    componentes = {}
    for nome in ("motor", "apps", "servicos", "desktop"):
        e = man24["componentes"][nome]
        shutil.copyfile(STAGING / e["arquivo"], SAIDA / e["arquivo"])
        assert sha256(SAIDA / e["arquivo"]) == e["sha256"]
        componentes[nome] = e
    componentes["shell"] = man25["componentes"]["shell"]
    manifesto = {
        "anterior": ANT25,
        "componentes": componentes,
        "drivers": [],
        "versao": 26,
    }
    texto = json.dumps(manifesto, indent=1, sort_keys=True,
                       ensure_ascii=False) + "\n"
    (SAIDA / "manifesto.json").write_text(texto, encoding="utf-8")
    subprocess.run(
        ["openssl", "pkeyutl", "-sign", "-inkey", str(CHAVE_PRIV),
         "-rawin", "-in", str(SAIDA / "manifesto.json"),
         "-out", str(SAIDA / "manifesto.json.sig")], check=True)
    subprocess.run(
        ["openssl", "pkeyutl", "-verify", "-pubin", "-inkey",
         str(CHAVE_PUB), "-rawin", "-in", str(SAIDA / "manifesto.json"),
         "-sigfile", str(SAIDA / "manifesto.json.sig")], check=True)
    print("fixture v26 sha256:", sha256(SAIDA / "manifesto.json"))


if __name__ == "__main__":
    sys.exit(main())
