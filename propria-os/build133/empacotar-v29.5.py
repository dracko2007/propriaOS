#!/usr/bin/env python3
"""build133: empacota a v29.5 (staging, NAO publica).

Rodada das queixas do dono de 2026-12-06 13:13 (hardware
real), executada em duplas (executor+revisor) sob
supervisao, sobre a v29 (build132):
  - F1 (desktop): crash do "Todos os programas" no Luna
    (ao_todos_luna com 0 args x despacho de area_clique
    com 1 - causa do pacote de crash real dele
    2026-12-06_123137-sessao-grafica) + auditoria de
    aridade da classe inteira (71 registros, 0 desencontros);
  - F2 (desktop): bliss redesenhado 1366x768 +
    wallpaper_mode=fit garantido + icones Luna conferidos
    item a item contra preview_icones_xp.png;
  - F5 item 3 (desktop 9.4.26): erro de verificacao de
    atualizacao nao e mais silencioso;
  - F3 (apps 9.3.30): tela Modelos sem pisca (selecao sem
    remontar) e sem atropelos (quebrar_med, sarjeta unica,
    itens inteiros na faixa);
  - Correcao pos-aceite (apps 9.3.31, item do dono
    2026-12-06 15:33): no modo Luna, o indice do app
    Configuracoes vira a janela "Painel de Controle" estilo
    XP do preview dele (todas as secoes numa tela so, itens
    grandes com icone, fundo claro) - ver
    build133/CORRECAO-CONFIG-LUNA.md;
  - Correcao pos-aceite 2 (apps 9.3.32 + desktop 9.4.27):
    caixa_arredondada() chamada na ordem documentada (raio
    como 6o argumento) nos 5 pontos portados na build129 -
    bloco de notas, calculadora, popup Data e Hora (2) e
    slots da barra Luna; na ordem antiga (fundo, borda,
    raio) o motor zerava o raio e deslocava as cores. Ver
    build133/correcao-caixa-arredondada/;
  - F5 itens 1-2 (shell 9.5.12 + apps): autorreparo do
    historico de atualizacoes (conferencia pela ordem do
    indice - C1 do revisor) e Atualizador sem ancora de
    salto; bancada 20/20;
  - F4 (motor 9.15): truncagem de texto de lista por
    largura medida + correcao do alfa dos PNGs (RGBA reto,
    XRender/ARGB32 com fallback) - quadrados escuros da
    bandeja; suites 12/12, 4/4, 12/12 no notebook dele.
  - Correcao pos-aceite 3 (motor 9.16, PLANO B do alfa -
    F4-revisao §4.2.3): a foto f4-02 do aceite consolidado
    REPROVOU o degrau A (sem compositor no IceWM, os cantos
    transparentes sairam PRETOS). O 9.16 troca o degrau A
    pela mascara XShape (a>=128) na janela-filha da imagem:
    fora da mascara aparece o fundo real (o gradiente),
    dentro vai a cor crua; sem SHAPE, o fallback opaco de
    sempre. A arvore do motor ganha libXext.so.6 (o 9.16
    liga -lXext). Suites 12/12, 4/4, 12/12 (musl, notebook)
    e par antes/depois local em Xvfb 1366x768:
    aceite/provas/plano-b-antes-9.15.png x
    plano-b-depois-9.16.png.
Servicos 9.4.30 byte-exato da v29.
Uso: python3 empacotar-v29.5.py
"""
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

RAIZ = Path.home() / "workspace/propria-os"
B133 = RAIZ / "build133"
OTA = RAIZ / "github-ota"
CHAVE_PRIV = RAIZ / "assinatura/chave-privada.pem"
CHAVE_PUB = RAIZ / "assinatura/chave-publica.pem"
ANT_V29 = "733437241140944ae1cf718f45311c784d1114b17bb623ec463317d4c3a59a93"

NOVOS = {
    "motor": (B133 / "comp-motor-arvore", "9.16"),
    "shell": (B133 / "comp-shell", "9.5.12"),
    "desktop": (B133 / "comp-desktop", "9.4.27"),
    "apps": (B133 / "comp-apps", "9.3.32"),
}
INTACTOS = ("servicos",)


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
    staging29 = OTA / "v29"
    man29 = json.loads((staging29 / "manifesto.json").read_text(encoding="utf-8"))
    assert sha256(staging29 / "manifesto.json") == ANT_V29
    componentes = {}

    staging = OTA / "v29.5"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    # walk link: o manifesto da v29, byte-exato
    shutil.copyfile(staging29 / "manifesto.json", staging / "manifesto-29.json")
    shutil.copyfile(staging29 / "manifesto.json.sig", staging / "manifesto-29.json.sig")
    assert sha256(staging / "manifesto-29.json") == ANT_V29

    # componentes inalterados: byte-exatos da v29
    for nome in INTACTOS:
        entrada = man29["componentes"][nome]
        shutil.copyfile(staging29 / entrada["arquivo"], staging / entrada["arquivo"])
        assert sha256(staging / entrada["arquivo"]) == entrada["sha256"]
        componentes[nome] = entrada
        print(nome, entrada["versao"], "byte-exato da v29")

    # componentes novos das arvores da build133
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

    soma = gravar_manifesto(staging / "manifesto.json", 29.5, ANT_V29,
                            componentes)
    print("manifesto v29.5 sha256:", soma)
    print("assinaturas verificadas com a chave publica.")


if __name__ == "__main__":
    sys.exit(main())
