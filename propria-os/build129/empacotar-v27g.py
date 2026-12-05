#!/usr/bin/env python3
"""Reempacota a v27 da build129 apos a correcao do desktop
(a funcao trecho nao e builtin do motor - era ajudante da
ia_conversa; o atualizar_slots da barra Luna a chamava e
uma janela de titulo longo derrubava a sessao na largada)
e gera a fixture 43.

v27 (github-ota/v27/): tarball do desktop 9.4.21
reconstruido com a ajudante trecho definida; manifesto
reassinado.

fixture 43 (build129/fixture-repo43/):
  * manifesto versao 43, anterior = sha256 da fixture 42
    (249afe76..., a aplicada no guest);
  * walk link manifesto-42.json/.sig da fixture-repo42;
  * desktop com ROTULO SO de fixture 9.4.23 (conteudo real
    9.4.21 corrigido); demais componentes com as entradas
    reais da v27 (apps 9.3.24 entra com o rotulo 9.3.26 e
    motor 9.14 com o rotulo 9.15, como o guest ja tem -
    mesma versao, o atualizador pula).
Uso: python3 empacotar-v27g.py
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
ANT_FIX42 = "249afe767b32a00a6c71dd91013082e265c24f10b1e307b90af3519a9b8bab51"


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

    arq = staging / "desktop-9.4.21.tar.gz"
    with tarfile.open(arq, "w:gz") as t:
        t.add(B129 / "comp-desktop", arcname=".")
    componentes["desktop"] = {
        "arquivo": arq.name,
        "sha256": sha256(arq),
        "tamanho": arq.stat().st_size,
        "versao": "9.4.21",
    }
    print("desktop 9.4.21 (corrigido)", componentes["desktop"]["sha256"],
          componentes["desktop"]["tamanho"])
    soma = gravar_manifesto(staging / "manifesto.json", 27,
                            ANT_V26, componentes)
    print("manifesto v27 sha256:", soma)

    # ---------- fixture 43 ----------
    fx = B129 / "fixture-repo43"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    man42 = B129 / "fixture-repo42/manifesto.json"
    assert sha256(man42) == ANT_FIX42
    shutil.copyfile(man42, fx / "manifesto-42.json")
    shutil.copyfile(B129 / "fixture-repo42/manifesto.json.sig",
                    fx / "manifesto-42.json.sig")
    rotulos = {"desktop": "9.4.23", "apps": "9.3.26", "motor": "9.15"}
    comp_fx = {}
    for nome, entrada in componentes.items():
        if nome in rotulos:
            arq_fx = fx / f"{nome}-{rotulos[nome]}.tar.gz"
            shutil.copyfile(staging / entrada["arquivo"], arq_fx)
            comp_fx[nome] = {
                "arquivo": arq_fx.name,
                "sha256": entrada["sha256"],
                "tamanho": entrada["tamanho"],
                "versao": rotulos[nome],
            }
        else:
            shutil.copyfile(staging / entrada["arquivo"],
                            fx / entrada["arquivo"])
            comp_fx[nome] = entrada
    soma43 = gravar_manifesto(fx / "manifesto.json", 43,
                              ANT_FIX42, comp_fx)
    print("fixture 43 sha256:", soma43)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
