#!/usr/bin/env python3
"""build131: empacota a v28.5 (staging, NAO publica).

Duas frentes de correcao sobre a v28 publicada:
  - FRENTE A (desktop 9.4.22): o Luna fiel ao preview do dono
    (menu Iniciar XP de duas colunas com rodape logoff/
    desligar, barra em gradiente com Janelas + slots +
    bandeja completa + relogio empilhado, popup Data e Hora,
    icones Meu Computador/Meus Documentos/Lixeira);
  - FRENTE B (servicos 9.4.29 + apps 9.3.26): a honestidade
    da IA - fallback ROTULADO (nunca eco disfarcado de
    geracao com "Fontes:"), deteccao de eco e o aviso de
    cabimento do gerenciador de modelos.
Motor 9.14 e shell 9.5.11 ficam byte-exatos da v28.

Este script:
  * monta o staging github-ota/v28.5 (walk link
    manifesto-28.json/.sig byte-exato do staging v28;
    manifesto novo com anterior = v28 eec8025e...);
  * gera a fixture 46 (anterior = fixture 45, e5c81e22...):
    desktop/servicos/apps novos baixam no guest; motor e
    shell com os rotulos reais sao pulados.
Uso: python3 empacotar-v28.5.py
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
B130 = RAIZ / "build130"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V28 = "eec8025e7f244234ce2eb16162ca57820345fa653325d39772e8672f814f9be4"
ANT_FIX45 = "e5c81e229a7491d88aff98c25de02cc9b294c8ef0faef528a1f49ea0053595a1"

NOVOS = {
    "desktop": (B131 / "comp-desktop", "9.4.22"),
    "servicos": (B131 / "comp-servicos", "9.4.29"),
    "apps": (B131 / "comp-apps", "9.3.26"),
}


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
    staging28 = OTA / "v28"
    man28 = json.loads((staging28 / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(staging28 / "manifesto.json") == ANT_V28
    componentes = {}

    staging = OTA / "v28.5"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # walk link: o manifesto da v28, byte-exato
    shutil.copyfile(staging28 / "manifesto.json", staging / "manifesto-28.json")
    shutil.copyfile(staging28 / "manifesto.json.sig", staging / "manifesto-28.json.sig")
    assert sha256(staging / "manifesto-28.json") == ANT_V28

    # componentes inalterados: byte-exatos da v28
    for nome in ("motor", "shell"):
        entrada = man28["componentes"][nome]
        shutil.copyfile(staging28 / entrada["arquivo"], staging / entrada["arquivo"])
        assert sha256(staging / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
        print(nome, entrada["versao"], "byte-exato da v28")

    # componentes novos das arvores da build131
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

    soma = gravar_manifesto(staging / "manifesto.json", 28.5, ANT_V28,
                            componentes)
    print("manifesto v28.5 sha256:", soma)

    # ---------- fixture 46 ----------
    fx45 = B130 / "fixture-repo45"
    assert sha256(fx45 / "manifesto.json") == ANT_FIX45
    fx = B131 / "fixture-repo46"
    if fx.exists():
        shutil.rmtree(fx)
    fx.mkdir(parents=True)
    shutil.copyfile(fx45 / "manifesto.json", fx / "manifesto-45.json")
    shutil.copyfile(fx45 / "manifesto.json.sig", fx / "manifesto-45.json.sig")
    for nome, entrada in componentes.items():
        shutil.copyfile(staging / entrada["arquivo"], fx / entrada["arquivo"])
    soma46 = gravar_manifesto(fx / "manifesto.json", 46, ANT_FIX45,
                              componentes)
    print("fixture 46 sha256:", soma46)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
