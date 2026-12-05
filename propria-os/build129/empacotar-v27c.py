#!/usr/bin/env python3
"""Reempacota a v27 da build129 apos a correcao do MOTOR
(botao_cor na forma de 9 argumentos do pacote do dono) e
gera a fixture 39.

v27 (github-ota/v27/): tarball do motor 9.14 reconstruido
com o binario corrigido; manifesto reassinado (anterior
continua a v26 publicada).

fixture 39 (build129/fixture-repo39/):
  * manifesto versao 39, anterior = sha256 da fixture 38
    (7deb133f..., a aplicada no guest);
  * walk link manifesto-38.json/.sig da fixture-repo38;
  * motor com ROTULO SO de fixture 9.15 (o conteudo e o
    motor real 9.14 corrigido; com o rotulo 9.14 o
    atualizador pularia a correcao, pois o guest ja tem
    um 9.14 instalado);
  * desktop com o rotulo de fixture 9.4.22 (conteudo real
    9.4.21 corrigido, o mesmo da fixture 38);
  * demais componentes com as entradas reais da v27.
Uso: python3 empacotar-v27c.py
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
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V26 = "dc5549ec38b4d3b2b1839775e15fb21f6edf80d3f86f17ec0f3911183f0ee140"
ANT_FIX38 = "7deb133f06203900db8bb0faa7911d5e144010f3443d228ab3267b4dc8634082"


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
    staging = OTA / "v27"
    man = json.loads((staging / "manifesto.json").read_text(encoding="utf-8"))
    assert man["anterior"] == ANT_V26
    componentes = man["componentes"]

    arq = staging / "motor-9.14.tar.gz"
    with tarfile.open(arq, "w:gz") as t:
        t.add(B129 / "comp-motor", arcname=".")
    componentes["motor"] = {
        "arquivo": arq.name,
        "sha256": sha256(arq),
        "tamanho": arq.stat().st_size,
        "versao": "9.14",
    }
    print("motor 9.14 (corrigido)", componentes["motor"]["sha256"],
          componentes["motor"]["tamanho"])
    soma = gravar_manifesto(staging / "manifesto.json", 27,
                            ANT_V26, componentes)
    print("manifesto v27 sha256:", soma)

    # ---------- fixture 39 ----------
    fx = B129 / "fixture-repo39"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    man38 = B129 / "fixture-repo38/manifesto.json"
    assert sha256(man38) == ANT_FIX38
    shutil.copyfile(man38, fx / "manifesto-38.json")
    shutil.copyfile(B129 / "fixture-repo38/manifesto.json.sig",
                    fx / "manifesto-38.json.sig")
    comp_fx = {}
    for nome, entrada in componentes.items():
        if nome == "motor":
            arq_fx = fx / "motor-9.15.tar.gz"
            shutil.copyfile(staging / entrada["arquivo"], arq_fx)
            comp_fx[nome] = {
                "arquivo": arq_fx.name,
                "sha256": entrada["sha256"],
                "tamanho": entrada["tamanho"],
                "versao": "9.15",
            }
        elif nome == "desktop":
            arq_fx = fx / "desktop-9.4.22.tar.gz"
            shutil.copyfile(staging / entrada["arquivo"], arq_fx)
            comp_fx[nome] = {
                "arquivo": arq_fx.name,
                "sha256": entrada["sha256"],
                "tamanho": entrada["tamanho"],
                "versao": "9.4.22",
            }
        else:
            shutil.copyfile(staging / entrada["arquivo"],
                            fx / entrada["arquivo"])
            comp_fx[nome] = entrada
    soma39 = gravar_manifesto(fx / "manifesto.json", 39,
                              ANT_FIX38, comp_fx)
    print("fixture 39 sha256:", soma39)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
