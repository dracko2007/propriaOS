#!/usr/bin/env python3
"""Arnês da Propria compilada (Etapa 10): transpila cada caso da suite
oficial com o compilador, compila com gcc -O2 e compara a saida com
testes/esperados/<nome>.txt - byte a byte, como o testar.py.

Uso: ./testar-compilado.py            (host, glibc)
     ./testar-compilado.py --musl     (dentro do chroot Alpine do
                                       Propria OS: compila e roda la,
                                       com musl e o gcc do chroot)

No modo --musl este script espera ja estar rodando dentro do chroot
(ou seja chamado por ele); quem monta o chroot e o relatorio da etapa.
Os casos e as entradas sao os mesmos do testar.py (importados dele).
"""
import os
import shutil
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.abspath(__file__))
ESPERADOS = os.path.join(RAIZ, "testes", "esperados")
sys.path.insert(0, RAIZ)
from testar import CASOS, nome_caso  # a suite oficial, sem duplicar a lista


def rodar_casos(musl=False):
    tmp = tempfile.mkdtemp(prefix="propria-compilado-")
    copia = os.path.join(tmp, "proj")
    shutil.copytree(RAIZ, copia, ignore=shutil.ignore_patterns(
        "__pycache__", "dist", "testes", ".git"))
    resultados = {}
    for arquivo, entrada in CASOS:
        nome = nome_caso(arquivo)
        binario = os.path.join(copia, "bin-" + nome)
        comp = subprocess.run(
            [sys.executable, os.path.join(copia, "compilador.py"), arquivo,
             "-o", binario],
            capture_output=True, text=True, cwd=copia, timeout=120)
        if comp.returncode != 0:
            resultados[nome] = (comp.returncode,
                                f"<falha de compilacao> {comp.stdout} {comp.stderr}")
            continue
        p = subprocess.run([binario], input=entrada, capture_output=True,
                           text=True, cwd=copia, timeout=30)
        resultados[nome] = (p.returncode, p.stdout.replace(copia, "<PROJ>"))
    shutil.rmtree(tmp, ignore_errors=True)
    return resultados


def main():
    musl = "--musl" in sys.argv
    resultados = rodar_casos(musl)
    falhas = 0
    for nome, (rc, saida) in resultados.items():
        caminho = os.path.join(ESPERADOS, nome + ".txt")
        with open(caminho, encoding="utf-8") as f:
            esperado = f.read()
        if rc == 0 and saida == esperado:
            print(f"OK            {nome}")
        else:
            falhas += 1
            print(f"FALHOU        {nome} (exit={rc})")
            print(f"  esperado: {esperado!r}")
            print(f"  obtido:   {saida!r}")
    total = len(resultados)
    ambiente = "musl/Alpine" if musl else "host/glibc"
    print(f"\n{total - falhas}/{total} testes passaram (compilado, {ambiente}).")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
