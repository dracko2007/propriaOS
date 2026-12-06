#!/usr/bin/env python3
"""build135: empacota a v31 (staging, NAO publica).

Rodada do modo nuvem (decisao do dono, 2026-12-06 23:43-23:47):
  - F1 (servicos 9.4.31): o ia.py ganha o provedor Gemini
    (generateContent) como motor PRIMARIO e o LLM local vira a
    reserva; gerar_texto() expoe a geracao com provedor para
    outros servicos; CLI "nuvem" (estado/configurar/testar/
    apagar) com a chave em dados/.config/ia-nuvem.conf (600),
    nunca embutida; motivos novos em linguagem simples
    (nuvem-rede/chave/cota/erro/sem-chave); resposta-origem.txt
    por turno; marca de origem nas notas ganha o provedor
    (provedor: nuvem|local, selo ia-nuvem/ia-local na
    Biblioteca); sintetizar_fala() pela TTS de nuvem do Google.
  - F4 (servicos 9.4.31): o Tarefas dentro do OS ganha os
    endpoints LOCAIS - tarefas-api.py serve /api/professor
    (apoiado no gerar_texto do ia.py, contrato igual ao da
    Vercel) e /api/tts na interface que o bundle servido
    espera; fim da espera de ~10 s ao trocar de questao.
  - F2 (apps 9.3.34): seletor Local/Nuvem na conversa da IA
    (padrao Nuvem quando configurada), tela de configuracao da
    chave (write-only, testar conexao, apagar), selo de origem
    nas respostas, medidor honesto na nuvem (janela=0), selo da
    Biblioteca com o provedor.
Motor 9.17, shell 9.5.12 e desktop 9.4.27 byte-exatos da v30.
Uso: python3 empacotar-v31.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B135 = RAIZ / "build135"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V30 = "52dae4f4555d5ae9a8c5b3292b5e57ec6ba80537873f720dbe5640ca33bf1769"

NOVOS = {
    "servicos": (B135 / "comp-servicos", "9.4.31"),
    "apps": (B135 / "comp-apps", "9.3.34"),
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
    staging30 = OTA / "v30"
    man30 = json.loads((staging30 / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(staging30 / "manifesto.json") == ANT_V30
    componentes = {}

    staging = OTA / "v31"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # walk link: o manifesto da v30, byte-exato
    shutil.copyfile(staging30 / "manifesto.json", staging / "manifesto-30.json")
    shutil.copyfile(staging30 / "manifesto.json.sig", staging / "manifesto-30.json.sig")
    assert sha256(staging / "manifesto-30.json") == ANT_V30

    # componentes inalterados: byte-exatos da v30
    for nome in INTACTOS:
        entrada = man30["componentes"][nome]
        shutil.copyfile(staging30 / entrada["arquivo"], staging / entrada["arquivo"])
        assert sha256(staging / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
        print(nome, entrada["versao"], "byte-exato da v30")

    # componentes novos das arvores da build135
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

    # GUARDA DE MODOS (build135, correcao do coordenador): a
    # copia das arvores achatou os modos p/ 0660 e o servicos
    # 9.4.31 saiu com os /etc/local.d/*.start SEM execucao -
    # no guest, nenhum servico/desktop subiu apos aplicar.
    # Daqui em diante o pacote so sai se os modos de todo
    # arquivo comum forem IGUAIS aos da v30 e todo .start
    # estiver executavel (0750).
    for nome, (arvore, versao) in NOVOS.items():
        entrada30 = man30["componentes"][nome]
        with tarfile.open(staging30 / entrada30["arquivo"]) as t:
            ref = {m.name: m.mode for m in t.getmembers()}
        with tarfile.open(staging / componentes[nome]["arquivo"]) as t:
            novo = {m.name: m.mode for m in t.getmembers()}
        for membro, modo in novo.items():
            if membro.endswith(".start"):
                assert modo == 0o750, (nome, membro, oct(modo))
            if membro in ref:
                # compara os bits de permissao (rwx); os bits
                # setuid/setgid de diretorio nao sobrevivem ao
                # tarfile e nao afetam execucao nem leitura -
                # a raiz "." da v30 carrega 02700 por acidente
                # historico da arvore de origem.
                assert ref[membro] & 0o777 == modo & 0o777, (
                    nome, membro, oct(ref[membro]), oct(modo))
        print(nome, ": modos conferidos contra a v30 (guarda ok)")

    soma = gravar_manifesto(staging / "manifesto.json", 31, ANT_V30,
                            componentes)
    print("manifesto v31 sha256:", soma)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
