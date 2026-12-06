#!/usr/bin/env python3
"""build134: empacota a v30 (staging, NAO publica).

Rodada do motor (queixas do dono em hardware real, 2026-12-06
20:43-20:46) + P1 de motor da auditoria do mesmo dia:
  - M1 (motor 9.17): fim do piscar - desenho bufferizado
    (Pixmap + XCopyArea) na camada de rotulos do pai e nas
    janelas de botao/campo/lista; area_clique sem cor_hover
    nao redesenha mais a cada travessia do mouse; mudar_texto
    sem o apagamento direto na janela; mudar_progresso pela
    via bufferizada. A barra do desktop NAO muda: o tique dela
    e mudar_texto, e a correcao e toda do motor.
  - M2 (motor 9.17): cursor de mao (XC_hand2) sobre botao,
    botao_cor, lista, imagem clicavel e area_clique; cursor
    de texto (XC_xterm) nos campos. Automatico, sem mudar
    assinaturas.
  - M3 (motor 9.17): builtin nova dica(elemento, texto) -
    balao de legenda apos ~0,6 s de mouse parado sobre o
    elemento (tipos com janela propria: 2, 3, 4, 5, 6).
  - M4 (motor 9.17): contencao dos P1 da auditoria -
    rede setjmp nos callbacks de clique/Enter/selecao/
    arrastar (erro em handler nao mata mais o app, vira
    aviso no stderr); trava de limite na pilha de
    tratadores do tentar/erro (128 - estouro vira erro
    tratavel, nao escrita fora do array/SIGSEGV);
    juntar() com checagem de tipo (erro tratavel em vez
    de SIGSEGV).
  - A1 (apps 9.3.33): gerenciador de Modelos com botao
    [Excluir] por modelo instalado (confirmacao inline;
    apaga .gguf + .info), linha de tamanho esperado x em
    disco por modelo, e o banner "o modelo nao subiu"
    apagando quando uma resposta real do modelo chega.
Shell 9.5.12, desktop 9.4.27 e servicos 9.4.30 byte-exatos
da v29.5.
Uso: python3 empacotar-v30.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B134 = RAIZ / "build134"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V29_5 = "b63655414a23c5eb33efeecb0f1d4b998aeb7b41be5120c66f0dcc7aff45d6ad"

NOVOS = {
    "motor": (B134 / "comp-motor-arvore", "9.17"),
    "apps": (B134 / "comp-apps", "9.3.33"),
}
INTACTOS = ("shell", "desktop", "servicos")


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
    staging29_5 = OTA / "v29.5"
    man29_5 = json.loads((staging29_5 / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(staging29_5 / "manifesto.json") == ANT_V29_5
    componentes = {}

    staging = OTA / "v30"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # walk link: o manifesto da v29.5, byte-exato
    shutil.copyfile(staging29_5 / "manifesto.json", staging / "manifesto-29.5.json")
    shutil.copyfile(staging29_5 / "manifesto.json.sig", staging / "manifesto-29.5.json.sig")
    assert sha256(staging / "manifesto-29.5.json") == ANT_V29_5

    # componentes inalterados: byte-exatos da v29.5
    for nome in INTACTOS:
        entrada = man29_5["componentes"][nome]
        shutil.copyfile(staging29_5 / entrada["arquivo"], staging / entrada["arquivo"])
        assert sha256(staging / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
        print(nome, entrada["versao"], "byte-exato da v29.5")

    # componentes novos das arvores da build134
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

    soma = gravar_manifesto(staging / "manifesto.json", 30, ANT_V29_5,
                            componentes)
    print("manifesto v30 sha256:", soma)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
