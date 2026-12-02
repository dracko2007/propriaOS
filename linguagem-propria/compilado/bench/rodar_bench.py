#!/usr/bin/env python3
"""Benchmarks da Etapa 10: o mesmo programa em 4 executores.

Executores: motor Python (./propria, VM), motor C interpretado
(motor-c/propria-c 9.4), Propria compilada (gcc -O2) e Rust
(rustc -O, contrapartes .rs nesta pasta, mesmo algoritmo).
Metodologia: mediana de 5 execucoes, tempo de parede por execucao
(processo inteiro), saidas conferidas iguais entre os executores
antes de medir. Uso: python3 compilado/bench/rodar_bench.py
"""
import os
import statistics
import subprocess
import sys
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
PROGRAMAS = ["loop", "textos", "numerica"]
REPETICOES = 5


def medir(comando, cwd):
    tempos = []
    saida = None
    for _ in range(REPETICOES):
        ini = time.perf_counter()
        p = subprocess.run(comando, capture_output=True, text=True, cwd=cwd)
        tempos.append(time.perf_counter() - ini)
        saida = p.stdout
        if p.returncode != 0:
            raise RuntimeError(f"falhou: {comando} -> {p.stderr}")
    return statistics.median(tempos), saida


def main():
    executores = {}
    # Propria compilada e Rust: compila uma vez, fora da medicao
    for nome in PROGRAMAS:
        bin_comp = os.path.join(AQUI, f"bin-compilada-{nome}")
        r = subprocess.run([sys.executable, os.path.join(RAIZ, "compilador.py"),
                            os.path.join(AQUI, nome + ".propria"), "-o", bin_comp],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stdout, r.stderr); return 1
        bin_rust = os.path.join(AQUI, f"bin-rust-{nome}")
        r = subprocess.run(["rustc", "-O", os.path.join(AQUI, nome + ".rs"),
                            "-o", bin_rust], capture_output=True, text=True)
        if r.returncode != 0:
            print("rustc falhou:", r.stderr); return 1
    executores["Motor Python (VM)"] = lambda n: [sys.executable, os.path.join(RAIZ, "propria.py"), os.path.join(AQUI, n + ".propria")]
    executores["Motor C interpretado 9.4"] = lambda n: [os.path.join(RAIZ, "motor-c", "propria-c"), os.path.join(AQUI, n + ".propria")]
    executores["Propria compilada 10.0"] = lambda n: [os.path.join(AQUI, f"bin-compilada-{n}")]
    executores["Rust (rustc -O)"] = lambda n: [os.path.join(AQUI, f"bin-rust-{n}")]

    print(f"{'Programa':<12}" + "".join(f"{e:>26}" for e in executores))
    resultados = {}
    for nome in PROGRAMAS:
        linha = f"{nome:<12}"
        saidas = {}
        for executor, comando in executores.items():
            tempo, saida = medir(comando(nome), RAIZ)
            resultados[(nome, executor)] = tempo
            saidas[executor] = saida
            linha += f"{tempo:>24.3f}s"
        base = saidas["Motor Python (VM)"]
        for executor, saida in saidas.items():
            if saida != base:
                print(f"SAIDAS DIFEREM em {nome} ({executor}):\n{saida!r}\nvs\n{base!r}")
                return 1
        print(linha)
    print("\nSaidas identicas nos 4 executores em todos os programas.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
