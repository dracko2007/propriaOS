#!/usr/bin/env python3
"""Empacota a OTA v24 da build125 (staging local, NAO publica).

- Move a cascata morta github-ota/v24 -> v24-cascata-morta.
- Cria github-ota/v24/ com:
  * tarballs motor-9.12, apps-9.3.21, servicos-9.4.23,
    desktop-9.4.13 (das arvores build125/comp-*);
  * walk link manifesto-23.json/.sig = copias byte-exatas do
    manifesto PUBLICADO v23 (github-ota/v23/manifesto.json);
  * manifesto.json (versao 24, anterior = sha256 da v23
    publicada, shell herdado da v23) assinado Ed25519 com a
    chave de assinatura do workspace; confere a assinatura
    com a chave publica no fim.
Uso: python3 empacotar-v24.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B125 = RAIZ / "build125"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANTERIOR = "1eb03db43417204aab33ab408b4d74a5814e3ced5926445db2a562aecf727f09"

COMPONENTES = [
    ("motor", "9.12", B125 / "comp-motor"),
    ("apps", "9.3.21", B125 / "comp-apps"),
    ("servicos", "9.4.23", B125 / "comp-servicos"),
    ("desktop", "9.4.13", B125 / "comp-desktop"),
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


def main():
    v23 = OTA / "v23"
    man23 = v23 / "manifesto.json"
    assert sha256(man23) == ANTERIOR, "v23 local nao bate com a publicada"
    sig23 = v23 / "manifesto.json.sig"

    morto = OTA / "v24"
    if morto.exists():
        destino = OTA / "v24-cascata-morta"
        assert not destino.exists(), "v24-cascata-morta ja existe"
        shutil.move(str(morto), str(destino))
        print("cascata morta movida para v24-cascata-morta/")
    staging = OTA / "v24"
    staging.mkdir(parents=True)

    shutil.copyfile(man23, staging / "manifesto-23.json")
    shutil.copyfile(sig23, staging / "manifesto-23.json.sig")
    assert sha256(staging / "manifesto-23.json") == ANTERIOR

    man23_json = json.loads(man23.read_text(encoding="utf-8"))
    componentes = {}
    for nome, versao, arvore in COMPONENTES:
        arq = staging / ("%s-%s.tar.gz" % (nome, versao))
        tarball(arvore, arq)
        componentes[nome] = {
            "arquivo": arq.name,
            "sha256": sha256(arq),
            "versao": versao,
        }
        print("tarball", arq.name, componentes[nome]["sha256"])
    componentes["shell"] = man23_json["componentes"]["shell"]

    manifesto = {
        "anterior": ANTERIOR,
        "componentes": componentes,
        "drivers": [],
        "versao": 24,
    }
    texto = json.dumps(manifesto, indent=1, sort_keys=True,
                       ensure_ascii=False) + "\n"
    (staging / "manifesto.json").write_text(texto, encoding="utf-8")
    subprocess.run(
        ["openssl", "pkeyutl", "-sign", "-inkey", str(CHAVE_PRIV),
         "-rawin", "-in", str(staging / "manifesto.json"),
         "-out", str(staging / "manifesto.json.sig")],
        check=True)
    subprocess.run(
        ["openssl", "pkeyutl", "-verify", "-pubin", "-inkey",
         str(CHAVE_PUB), "-rawin", "-in", str(staging / "manifesto.json"),
         "-sigfile", str(staging / "manifesto.json.sig")],
        check=True)
    print("manifesto v24 sha256:", sha256(staging / "manifesto.json"))
    print("assinatura verificada com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
