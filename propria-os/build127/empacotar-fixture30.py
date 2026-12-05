#!/usr/bin/env python3
"""Fixture 30: so o desktop muda (9.4.15 -> 9.4.16, a correcao
do spawn de energia adiado para o tique). anterior = sha256
da fixture 29 APLICADA no guest (2006ceef..., preservada em
fixture29-orig/). Os demais componentes repetem as entradas
da fixture 29 (rotulos iguais = o atualizador pula).
Uso: python3 empacotar-fixture30.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B127 = RAIZ / "build127"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_FIX29 = "2006ceef830b8a324b5a51941b90c43d3672e970a961764f7f998e48f1ba4d78"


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
    orig29 = B127 / "fixture29-orig/manifesto.json"
    assert sha256(orig29) == ANT_FIX29, "fixture 29 preservada nao bate"
    comp29 = json.loads(orig29.read_text(encoding="utf-8"))["componentes"]

    # o tarball do desktop 9.4.16 vem do staging real da v25.5
    # (gerado pelo empacotar-v25.5.py atualizado)
    desk = OTA / "v25.5/desktop-9.4.16.tar.gz"
    assert desk.exists(), "rode o empacotar-v25.5.py antes"
    man255 = json.loads((OTA / "v25.5/manifesto.json")
                        .read_text(encoding="utf-8"))
    entrada_desk = man255["componentes"]["desktop"]
    assert entrada_desk["versao"] == "9.4.16"
    assert sha256(desk) == entrada_desk["sha256"]

    fx = B127 / "fixture-repo30"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    shutil.copyfile(orig29, fx / "manifesto-29.json")
    shutil.copyfile(B127 / "fixture29-orig/manifesto.json.sig",
                    fx / "manifesto-29.json.sig")
    shutil.copyfile(desk, fx / desk.name)

    comp = dict(comp29)
    comp["desktop"] = entrada_desk
    manifesto = {
        "anterior": ANT_FIX29,
        "componentes": comp,
        "drivers": [],
        "versao": 30,
    }
    texto = json.dumps(manifesto, indent=1, sort_keys=True,
                       ensure_ascii=False) + "\n"
    alvo = fx / "manifesto.json"
    alvo.write_text(texto, encoding="utf-8")
    assinar(alvo)
    print("fixture 30 sha256:", sha256(alvo))
    print("desktop:", entrada_desk)
    print("assinatura verificada com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
