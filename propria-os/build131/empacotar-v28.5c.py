#!/usr/bin/env python3
"""build131 (correcao 2 do aceite): desktop 9.4.24 e a
fixture 48.

O item "Meu Computador" do menu Iniciar abre o PCManFM em
/opt/propria; o icone da area de trabalho passa a abrir O
MESMO destino (Exec=pcmanfm /opt/propria no
interface-aplicar) - na 9.4.23 ele apontava para o app
arquivos.propria, destino diferente com o mesmo nome.

  * staging github-ota/v28.5: so o tarball do desktop e
    novo; apps 9.3.27 e servicos 9.4.29 sao os arquivos
    byte-exatos da emissao anterior (empacotar-v28.5b);
  * fixture 48 (anterior = fixture 47, 2f74fc52...): idem
    sobre a fixture 47.
Uso: python3 empacotar-v28.5c.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B131 = RAIZ / "build131"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V28 = "eec8025e7f244234ce2eb16162ca57820345fa653325d39772e8672f814f9be4"
ANT_FIX47 = "2f74fc5266b7d33de9159e263b7ada98758250710807b7454a6451ff85e28c08"
VER_DESKTOP = "9.4.24"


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
    staging = OTA / "v28.5"
    man_atual = json.loads((staging / "manifesto.json").read_text(encoding="utf-8"))
    componentes = dict(man_atual["componentes"])

    # desktop novo da arvore corrigida
    arq = staging / ("desktop-%s.tar.gz" % VER_DESKTOP)
    with tarfile.open(arq, "w:gz") as t:
        t.add(B131 / "comp-desktop", arcname=".")
    velho = staging / componentes["desktop"]["arquivo"]
    componentes["desktop"] = {
        "arquivo": arq.name,
        "sha256": sha256(arq),
        "tamanho": arq.stat().st_size,
        "versao": VER_DESKTOP,
    }
    print("desktop", VER_DESKTOP, componentes["desktop"]["sha256"],
          componentes["desktop"]["tamanho"])
    if velho != arq and velho.exists():
        velho.unlink()
    soma = gravar_manifesto(staging / "manifesto.json", 28.5, ANT_V28,
                            componentes)
    print("manifesto v28.5 sha256:", soma)

    # ---------- fixture 48 ----------
    fx47 = B131 / "fixture-repo47"
    assert sha256(fx47 / "manifesto.json") == ANT_FIX47
    man47 = json.loads((fx47 / "manifesto.json").read_text(encoding="utf-8"))
    fx = B131 / "fixture-repo48"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    shutil.copyfile(fx47 / "manifesto.json", fx / "manifesto-47.json")
    shutil.copyfile(fx47 / "manifesto.json.sig", fx / "manifesto-47.json.sig")
    comp_fx = {}
    for nome, entrada in man47["componentes"].items():
        if nome == "desktop":
            entrada = componentes["desktop"]
            shutil.copyfile(staging / entrada["arquivo"],
                            fx / entrada["arquivo"])
        else:
            shutil.copyfile(fx47 / entrada["arquivo"],
                            fx / entrada["arquivo"])
        comp_fx[nome] = entrada
        print("fixture:", nome, entrada["versao"], entrada["arquivo"])
    soma48 = gravar_manifesto(fx / "manifesto.json", 48, ANT_FIX47,
                              comp_fx)
    print("fixture 48 sha256:", soma48)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
