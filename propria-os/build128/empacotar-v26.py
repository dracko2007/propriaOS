#!/usr/bin/env python3
"""Empacota a OTA v26 da build128 (staging local, NAO publica)
e a fixture 32 para a prova no guest do rig.

v26 (github-ota/v26/):
  * walk link manifesto-25.5.json/.sig = copias byte-exatas
    do manifesto PUBLICADO v25.5 final (github-ota/v25.5/,
    sha256 a387649e...);
  * manifesto.json (versao 26, anterior = sha256 da v25.5
    publicada) assinado Ed25519; assinatura conferida no fim;
  * componentes alterados das arvores build128/comp-*:
    desktop 9.4.17, servicos 9.4.26;
  * inalterados (motor 9.13, shell 9.5.11, apps 9.3.23):
    tarballs e entradas byte-exatos da v25.5 publicada.

fixture 32 (build128/fixture-repo32/):
  * manifesto versao 32, anterior = sha256 da fixture 30
    (8b3894b1..., a aplicada no guest do rig);
  * walk link manifesto-30.json/.sig da fixture-repo30;
  * desktop com o rotulo real 9.4.17 (sem colisao);
  * servicos com rotulo SO de fixture 9.4.27 (o conteudo e
    a arvore real 9.4.26; o rotulo real colidiria com o
    9.4.26-fixture da fixture 30 e o atualizador pularia);
  * apps/motor/shell com as entradas da v25.5 (apps pula:
    o versao.txt instalado ja e 9.3.23).
Uso: python3 empacotar-v26.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B128 = RAIZ / "build128"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V255 = "a387649e69384cdd643d685ff704f6b3a335e345a9a5514636ec95895817748f"
ANT_FIX30 = "8b3894b1bbf432855e9af155a811c0b133850f574821369b1727b331719e32a3"

NOVOS = [
    ("desktop", "9.4.19", B128 / "comp-desktop"),
    ("servicos", "9.4.26", B128 / "comp-servicos"),
]
ROTULO_FIXTURE = {"servicos": "9.4.27"}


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
    man255 = OTA / "v25.5/manifesto.json"
    assert sha256(man255) == ANT_V255, "v25.5 local nao bate com a publicada"
    comp255 = json.loads(man255.read_text(encoding="utf-8"))["componentes"]

    staging = OTA / "v26"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    shutil.copyfile(man255, staging / "manifesto-25.5.json")
    shutil.copyfile(OTA / "v25.5/manifesto.json.sig",
                    staging / "manifesto-25.5.json.sig")
    assert sha256(staging / "manifesto-25.5.json") == ANT_V255

    componentes = {}
    for nome in ("motor", "shell", "apps"):
        entrada = comp255[nome]
        shutil.copyfile(OTA / "v25.5" / entrada["arquivo"],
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

    soma = gravar_manifesto(staging / "manifesto.json", 26,
                            ANT_V255, componentes)
    print("manifesto v26 sha256:", soma)

    # ---------- fixture 32 ----------
    fx = B128 / "fixture-repo32"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    shutil.copyfile(RAIZ / "build127/fixture-repo30/manifesto.json",
                    fx / "manifesto-30.json")
    shutil.copyfile(RAIZ / "build127/fixture-repo30/manifesto.json.sig",
                    fx / "manifesto-30.json.sig")
    assert sha256(fx / "manifesto-30.json") == ANT_FIX30
    comp_fx = {}
    for nome in ("motor", "shell", "apps"):
        entrada = comp255[nome]
        shutil.copyfile(OTA / "v25.5" / entrada["arquivo"],
                        fx / entrada["arquivo"])
        comp_fx[nome] = entrada
    for nome, versao, _ in NOVOS:
        entrada = dict(componentes[nome])
        rotulo_fx = ROTULO_FIXTURE.get(nome, versao)
        if rotulo_fx != versao:
            arq_fx = fx / ("%s-%s.tar.gz" % (nome, rotulo_fx))
            shutil.copyfile(staging / entrada["arquivo"], arq_fx)
            entrada = dict(entrada, arquivo=arq_fx.name, versao=rotulo_fx)
        else:
            shutil.copyfile(staging / entrada["arquivo"],
                            fx / entrada["arquivo"])
        comp_fx[nome] = entrada
    soma32 = gravar_manifesto(fx / "manifesto.json", 32,
                              ANT_FIX30, comp_fx)
    print("fixture 32 sha256:", soma32)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
