#!/usr/bin/env python3
"""Empacota a OTA v25.5 da build127 (staging local, NAO publica)
e a fixture 29 para a prova no guest do rig.

v25.5 (github-ota/v25.5/):
  * walk link manifesto-25.json/.sig = copias byte-exatas do
    manifesto PUBLICADO v25 (github-ota/v25/manifesto.json,
    sha256 f147e3b1...);
  * manifesto.json (versao 25.5, anterior = sha256 da v25
    publicada) assinado Ed25519; assinatura conferida no fim;
  * componentes alterados empacotados das arvores
    build127/comp-*: apps 9.3.23, servicos 9.4.25,
    desktop 9.4.15;
  * componentes NAO alterados (motor 9.13, shell 9.5.11):
    tarballs e entradas do manifesto copiados byte-exatos da
    v25 publicada - rotulo igual ja faz o atualizador pular,
    e o hash igual mantem a cadeia honesta.

fixture 29 (build127/fixture-repo/):
  * manifesto versao 29, anterior = sha256 da fixture 28
    (49a267fd..., a que o guest do rig tem aplicada);
  * apps/servicos com rotulos SO de fixture (9.3.24/9.4.26) -
    os rotulos reais (9.3.23/9.4.25) colidiriam com os da
    fixture 28 e o atualizador pularia o conteudo novo; os
    tarballs sao copias byte-exatas dos reais (o truque da
    build126: o atualizador confia no manifesto);
  * desktop com o rotulo real 9.4.15 (sem colisao);
  * motor/shell com as entradas da v25 (os tarballs ja moram
    no repo126 do rig).
Uso: python3 empacotar-v25.5.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B127 = RAIZ / "build127"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V25 = "f147e3b1e91f7b12f0c781cb72864aec0c6c2b24ae8450da9115fb6d1524f84a"
ANT_FIX28 = "49a267fd651db19e7969f89e17adbea3292fd09cc501ab7924fd212f0acd6f16"

NOVOS = [
    ("apps", "9.3.23", B127 / "comp-apps"),
    ("servicos", "9.4.25", B127 / "comp-servicos"),
    ("desktop", "9.4.16", B127 / "comp-desktop"),
]
# rotulos so de fixture para os componentes cujo rotulo real
# colide com o da fixture 28 aplicada no guest
ROTULO_FIXTURE = {"apps": "9.3.24", "servicos": "9.4.26"}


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
    man25 = OTA / "v25/manifesto.json"
    assert sha256(man25) == ANT_V25, "v25 local nao bate com a publicada"
    comp25 = json.loads(man25.read_text(encoding="utf-8"))["componentes"]

    staging = OTA / "v25.5"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    shutil.copyfile(man25, staging / "manifesto-25.json")
    shutil.copyfile(OTA / "v25/manifesto.json.sig",
                    staging / "manifesto-25.json.sig")
    assert sha256(staging / "manifesto-25.json") == ANT_V25

    componentes = {}
    # inalterados: tarball + entrada byte-exatos da v25
    for nome in ("motor", "shell"):
        entrada = comp25[nome]
        shutil.copyfile(OTA / "v25" / entrada["arquivo"],
                        staging / entrada["arquivo"])
        assert sha256(staging / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
        print("inalterado", entrada["arquivo"], entrada["sha256"])
    # alterados: tarball novo da arvore build127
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

    soma = gravar_manifesto(staging / "manifesto.json", 25.5,
                            ANT_V25, componentes)
    print("manifesto v25.5 sha256:", soma)

    # ---------- fixture 29 ----------
    fx = B127 / "fixture-repo"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    comp_fx = {}
    for nome in ("motor", "shell"):
        comp_fx[nome] = comp25[nome]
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
    soma29 = gravar_manifesto(fx / "manifesto.json", 29,
                              ANT_FIX28, comp_fx)
    print("fixture 29 sha256:", soma29)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
