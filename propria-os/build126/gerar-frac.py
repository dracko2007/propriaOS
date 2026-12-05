#!/usr/bin/env python3
"""Gera os manifestos da prova da cadeia FRACIONADA (shell
9.5.11) em build126/frac-repo/:

  manifesto-24.json   = a v24 PUBLICADA, byte-exata (base)
  manifesto-25.json   = a v25 empacotada, byte-exata
  manifesto-25.5.json = versao 25.5, anterior = sha da v25,
                        apps com versao ficticia 9.3.23 (so
                        para o verificar enxergar novidade;
                        componentes nunca sao baixados aqui)
  manifesto-26.json   = versao 26, anterior = sha da 25.5,
                        apps ficticia 9.3.24

Cenarios provados no guest (atualizar verificar):
  A) base 24 -> alvo 25.5: a caminhada atravessa o elo 25;
  B) base 25 -> alvo 25.5: passo direto, sem caminhada;
  C) base 25 -> alvo 26: a caminhada atravessa o elo 25.5
     SEM aplicar os componentes dela.
O alvo de cada cenario e copiado para manifesto.json (+ .sig)
no host antes de cada verificacao.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B126 = RAIZ / "build126"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
SHA24 = "1814ec7d5cbbcb40bb3eed3296bd47d02c1fcf2b2c25417168486fd634cb440f"
SHA25 = "f147e3b1e91f7b12f0c781cb72864aec0c6c2b24ae8450da9115fb6d1524f84a"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def assinar(alvo: Path):
    subprocess.run(
        ["openssl", "pkeyutl", "-sign", "-inkey", str(CHAVE_PRIV),
         "-rawin", "-in", str(alvo), "-out", str(alvo) + ".sig"],
        check=True)
    subprocess.run(
        ["openssl", "pkeyutl", "-verify", "-pubin", "-inkey",
         str(CHAVE_PUB), "-rawin", "-in", str(alvo),
         "-sigfile", str(alvo) + ".sig"], check=True)


def variante(orig: dict, versao, anterior, apps_versao):
    m = json.loads(json.dumps(orig))
    m["versao"] = versao
    m["anterior"] = anterior
    m["componentes"]["apps"] = dict(m["componentes"]["apps"])
    m["componentes"]["apps"]["versao"] = apps_versao
    return m


def gravar(destino: Path, m: dict):
    texto = json.dumps(m, indent=1, sort_keys=True,
                       ensure_ascii=False) + "\n"
    destino.write_text(texto, encoding="utf-8")
    assinar(destino)
    return sha256(destino)


def main():
    man24 = OTA / "v24/manifesto.json"
    man25 = OTA / "v25/manifesto.json"
    assert sha256(man24) == SHA24
    assert sha256(man25) == SHA25
    base25 = json.loads(man25.read_text(encoding="utf-8"))

    saida = B126 / "frac-repo"
    if saida.exists():
        shutil.rmtree(saida)
    saida.mkdir(parents=True)
    shutil.copyfile(man24, saida / "manifesto-24.json")
    shutil.copyfile(OTA / "v24/manifesto.json.sig",
                    saida / "manifesto-24.json.sig")
    shutil.copyfile(man25, saida / "manifesto-25.json")
    shutil.copyfile(OTA / "v25/manifesto.json.sig",
                    saida / "manifesto-25.json.sig")

    m255 = variante(base25, 25.5, SHA25, "9.3.23")
    sha255 = gravar(saida / "manifesto-25.5.json", m255)
    print("manifesto 25.5 sha256:", sha255)
    m26 = variante(base25, 26, sha255, "9.3.24")
    sha26 = gravar(saida / "manifesto-26.json", m26)
    print("manifesto 26 sha256:", sha26)
    print("frac-repo pronto.")


if __name__ == "__main__":
    sys.exit(main())
