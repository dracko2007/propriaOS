#!/usr/bin/env python3
"""build132: empacota a v29 (staging, NAO publica).

Rodada de correcoes da IA aprovada pelo dono (2026-12-06),
sobre a v28.5 publicada:
  - FRENTE 1 (servicos 9.4.30 + apps 9.3.28): nota nascida
    de resposta da IA ganha a marca de origem
    (origem: resposta-da-ia) e NUNCA e servida como fonte -
    nem fundamentando, nem no fallback; a Biblioteca mostra
    o selo e marca/desmarca com um toque;
  - FRENTE 2 (idem): o motivo da falha de subida do modelo
    (memoria/arquivo/desconhecido) vira frase simples na
    tela do app e no fim da resposta do shell.
Motor 9.14, shell 9.5.11 e desktop 9.4.24 byte-exatos da
v28.5. A aritmetica da cadeia foi conferida na fonte da
shell 9.5.11 (candidatos v+0.5 e v+1): de 28.5, o 29 e o
passo direto +0,5.

Este script monta SO o staging github-ota/v29 (walk link
manifesto-28.5.json/.sig byte-exato do staging v28.5;
manifesto novo com anterior = v28.5 ebdfdb90...). A fixture
do aceite nasce depois, ancorada no estado inicial do
guest NOVO (instalacao limpa do ISO 9.1.3 - ordem do dono:
"comece do zero no KVM").
Uso: python3 empacotar-v29.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B132 = RAIZ / "build132"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V285 = "ebdfdb90dd069a65c655d903d1652b0cf3d51685461b8ea85480840f7f0af512"

NOVOS = {
    "servicos": (B132 / "comp-servicos", "9.4.30"),
    "apps": (B132 / "comp-apps", "9.3.28"),
}
INTACTOS = ("motor", "shell", "desktop")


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
    staging285 = OTA / "v28.5"
    man285 = json.loads((staging285 / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(staging285 / "manifesto.json") == ANT_V285
    componentes = {}

    staging = OTA / "v29"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # walk link: o manifesto da v28.5, byte-exato
    shutil.copyfile(staging285 / "manifesto.json", staging / "manifesto-28.5.json")
    shutil.copyfile(staging285 / "manifesto.json.sig", staging / "manifesto-28.5.json.sig")
    assert sha256(staging / "manifesto-28.5.json") == ANT_V285

    # componentes inalterados: byte-exatos da v28.5
    for nome in INTACTOS:
        entrada = man285["componentes"][nome]
        shutil.copyfile(staging285 / entrada["arquivo"], staging / entrada["arquivo"])
        assert sha256(staging / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
        print(nome, entrada["versao"], "byte-exato da v28.5")

    # componentes novos das arvores da build132
    for nome, (arvore, versao) in NOVOS.items():
        arq = staging / ("%s-%s.tar.gz" % (nome, versao))
        with tarfile.open(arq, "w:gz") as t:
            t.add(arvore, arcname=".")
        componentes[nome] = {
            "arquivo": arq.name,
            "sha256": sha256(arq),
            "tamanho": arq.stat().st_size,
            "versao": versao,
        }
        print(nome, versao, componentes[nome]["sha256"],
              componentes[nome]["tamanho"])

    soma = gravar_manifesto(staging / "manifesto.json", 29, ANT_V285,
                            componentes)
    print("manifesto v29 sha256:", soma)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
