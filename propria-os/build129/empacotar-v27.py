#!/usr/bin/env python3
"""Empacota a OTA v27 da build129 (staging local, NAO publica)
e a fixture 37 para a prova no guest do rig.

v27 (github-ota/v27/):
  * walk link manifesto-26.json/.sig = copias byte-exatas
    do manifesto PUBLICADO v26 (github-ota/v26/,
    sha256 dc5549ec...);
  * manifesto.json (versao 27, anterior = sha256 da v26
    publicada) assinado Ed25519; assinatura conferida no fim;
  * componentes novos das arvores build129/comp-*:
    motor 9.14, desktop 9.4.21, apps 9.3.24;
  * inalterados (shell 9.5.11, servicos 9.4.26): tarballs e
    entradas byte-exatos da v26 publicada.

fixture 37 (build129/fixture-repo37/):
  * manifesto versao 37, anterior = sha256 da fixture 36
    (11a92c0e..., a aplicada no guest do rig, de conteudo
    igual a v26 real mas com manifesto proprio de fixture);
  * walk link manifesto-36.json/.sig da fixture-repo36;
  * os 5 componentes com as entradas REAIS da v27 (a
    fixture 36 ja usava os rotulos reais, sem colisao).
Uso: python3 empacotar-v27.py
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
B128 = RAIZ / "build128"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V26 = "dc5549ec38b4d3b2b1839775e15fb21f6edf80d3f86f17ec0f3911183f0ee140"
ANT_FIX36 = "11a92c0e51cbfde2d41e6b143c817bb122d1e721628d3d58d7aa53a220ac8391"

NOVOS = [
    ("motor", "9.14", B129 / "comp-motor"),
    ("desktop", "9.4.21", B129 / "comp-desktop"),
    ("apps", "9.3.24", B129 / "comp-apps"),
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
    man26 = OTA / "v26/manifesto.json"
    assert sha256(man26) == ANT_V26, "v26 local nao bate com a publicada"
    comp26 = json.loads(man26.read_text(encoding="utf-8"))["componentes"]

    staging = OTA / "v27"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    shutil.copyfile(man26, staging / "manifesto-26.json")
    shutil.copyfile(OTA / "v26/manifesto.json.sig",
                    staging / "manifesto-26.json.sig")
    assert sha256(staging / "manifesto-26.json") == ANT_V26

    componentes = {}
    for nome in ("shell", "servicos"):
        entrada = comp26[nome]
        shutil.copyfile(OTA / "v26" / entrada["arquivo"],
                        staging / entrada["arquivo"])
        assert sha256(staging / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
        print("inalterado", entrada["arquivo"], entrada["sha256"])
    for nome, versao, arvore in NOVOS:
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

    soma = gravar_manifesto(staging / "manifesto.json", 27,
                            ANT_V26, componentes)
    print("manifesto v27 sha256:", soma)

    # ---------- fixture 37 ----------
    fx = B129 / "fixture-repo37"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    man36 = B128 / "fixture-repo36/manifesto.json"
    assert sha256(man36) == ANT_FIX36
    shutil.copyfile(man36, fx / "manifesto-36.json")
    shutil.copyfile(B128 / "fixture-repo36/manifesto.json.sig",
                    fx / "manifesto-36.json.sig")
    for nome, entrada in componentes.items():
        shutil.copyfile(staging / entrada["arquivo"],
                        fx / entrada["arquivo"])
        assert sha256(fx / entrada["arquivo"]) == entrada["sha256"]
    soma37 = gravar_manifesto(fx / "manifesto.json", 37,
                              ANT_FIX36, componentes)
    print("fixture 37 sha256:", soma37)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
