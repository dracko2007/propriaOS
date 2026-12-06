#!/usr/bin/env python3
"""build132: monta as fixtures do aceite do zero.

fixture-A = o conteudo EXATO da v28.5 (componentes do
staging publicado), com anterior = estado inicial da
cadeia do guest novo (descoberto com `atualizar
historico` depois da instalacao limpa) e versao 28.5.
fixture-B = o conteudo EXATO da v29 (staging local),
anterior = sha do manifesto da fixture-A, versao 29.

Uso: python3 montar-fixtures.py <sha-inicial-do-guest>
Saida: build132/fixture-A/ e build132/fixture-B/
(servir UMA de cada vez na porta do rig; o guest aplica
A, reinicia, aplica B, reinicia).
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B132 = RAIZ / "build132"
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


def montar(destino: Path, staging: Path, versao, anterior):
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    man = json.loads((staging / "manifesto.json").read_text(encoding="utf-8"))
    componentes = {}
    for nome, entrada in man["componentes"].items():
        shutil.copyfile(staging / entrada["arquivo"],
                        destino / entrada["arquivo"])
        assert sha256(destino / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
    soma = gravar_manifesto(destino / "manifesto.json", versao,
                            anterior, componentes)
    print(destino.name, "manifesto sha:", soma)
    return soma


def main():
    inicial = sys.argv[1]
    sha_a = montar(B132 / "fixture-A", OTA / "v28.5", 28.5, inicial)
    montar(B132 / "fixture-B", OTA / "v29", 29, sha_a)


if __name__ == "__main__":
    main()
