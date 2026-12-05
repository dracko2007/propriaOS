#!/usr/bin/env python3
"""Suite da ponte com o kernel (motor 9.7, build112): casos que so
fazem sentido no motor C (a ponte e so dele, como a GUI). Roda cada
programa de testes/ponte/ numa copia limpa do projeto com o motor C
e compara a saida com testes/esperados-ponte/<nome>.txt.
Uso: ./testar-ponte.py           (verifica)
     ./testar-ponte.py --gerar   (regrava os esperados)
"""
import os
import shutil
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.abspath(__file__))
ESPERADOS = os.path.join(RAIZ, "testes", "esperados-ponte")
CASOS = [
    "ponte_formatos",
    "ponte_arquivos",
    "ponte_erros",
    "ponte_netlink",
]


def rodar_casos():
    tmp = tempfile.mkdtemp(prefix="propria-ponte-")
    copia = os.path.join(tmp, "proj")
    shutil.copytree(RAIZ, copia, ignore=shutil.ignore_patterns(
        "__pycache__", "dist", "testes", ".git"))
    motor = os.path.join(RAIZ, "motor-c", "propria-c")
    resultados = {}
    for nome in CASOS:
        prog = os.path.join(RAIZ, "testes", "ponte", nome + ".propria")
        p = subprocess.run(
            [motor, prog],
            capture_output=True, text=True, cwd=copia, timeout=30)
        resultados[nome] = (p.returncode,
                            p.stdout.replace(copia, "<PROJ>"))
    shutil.rmtree(tmp, ignore_errors=True)
    return resultados


def main():
    gerar = "--gerar" in sys.argv
    resultados = rodar_casos()
    if gerar:
        os.makedirs(ESPERADOS, exist_ok=True)
        for nome, (rc, saida) in resultados.items():
            with open(os.path.join(ESPERADOS, nome + ".txt"), "w",
                      encoding="utf-8") as f:
                f.write(saida)
        print(f"Esperados regravados: {len(resultados)} casos.")
        return 0
    falhas = 0
    for nome, (rc, saida) in resultados.items():
        caminho = os.path.join(ESPERADOS, nome + ".txt")
        if not os.path.exists(caminho):
            print(f"SEM ESPERADO  {nome}")
            falhas += 1
            continue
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
    print(f"\n{total - falhas}/{total} testes da ponte passaram.")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
