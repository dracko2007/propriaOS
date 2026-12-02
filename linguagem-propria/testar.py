#!/usr/bin/env python3
"""Suite de testes da Propria: roda cada programa numa copia limpa do
projeto e compara a saida com testes/esperados/<nome>.txt.
Uso: ./testar           (verifica)
     ./testar --gerar   (regrava os esperados a partir da saida atual)
"""
import os
import shutil
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.abspath(__file__))
ESPERADOS = os.path.join(RAIZ, "testes", "esperados")

# (arquivo, entrada_padrao ou None)
CASOS = [
    ("exemplos/ola.propria", None),
    ("exemplos/pergunta.propria", "Tadao\n"),
    ("exemplos/arquivos.propria", None),
    ("exemplos/erros.propria", None),
    ("exemplos/escopo.propria", None),
    ("exemplos/modulos.propria", None),
    ("exemplos/texto_listas.propria", None),
    ("apps/loja.propria", None),
    ("apps/torrent.propria", None),
    ("apps/loja_persistente.propria", None),
    ("apps/loja_v16.propria", None),
    ("exemplos/sha256.propria", None),
]

def nome_caso(arquivo):
    return arquivo.replace("/", "__").replace(".propria", "")

def rodar_casos(motor=None):
    """Roda todos os casos numa copia temporaria; devolve {nome: (rc, saida)}."""
    tmp = tempfile.mkdtemp(prefix="propria-testes-")
    copia = os.path.join(tmp, "proj")
    shutil.copytree(RAIZ, copia, ignore=shutil.ignore_patterns(
        "__pycache__", "dist", "testes", ".git"))
    resultados = {}
    env = dict(os.environ)
    if motor == "c":
        comando_base = [os.path.join(RAIZ, "motor-c", "propria-c")]
    elif motor == "propria":
        comando_base = [sys.executable, os.path.join(copia, "propria.py"), "motor.propria"]
    elif motor == "propria-c":
        comando_base = [os.path.join(RAIZ, "motor-c", "propria-c"), "motor.propria"]
    else:
        comando_base = [sys.executable, os.path.join(copia, "propria.py")]
        if motor: env["PROPRIA_MOTOR"] = motor
    for arquivo, entrada in CASOS:
        p = subprocess.run(
            comando_base + [arquivo],
            input=entrada, capture_output=True, text=True, cwd=copia,
            env=env, timeout=30)
        resultados[nome_caso(arquivo)] = (p.returncode, p.stdout.replace(copia, "<PROJ>"))
    shutil.rmtree(tmp, ignore_errors=True)
    return resultados

def main():
    gerar = "--gerar" in sys.argv
    motor = None
    for a in sys.argv[1:]:
        if a.startswith("--motor="): motor = a.split("=", 1)[1]
    resultados = rodar_casos(motor)
    if gerar:
        os.makedirs(ESPERADOS, exist_ok=True)
        for nome, (rc, saida) in resultados.items():
            with open(os.path.join(ESPERADOS, nome + ".txt"), "w", encoding="utf-8") as f:
                f.write(saida)
        print(f"Esperados regravados: {len(resultados)} casos.")
        return 0
    falhas = 0
    for nome, (rc, saida) in resultados.items():
        caminho = os.path.join(ESPERADOS, nome + ".txt")
        if not os.path.exists(caminho):
            print(f"SEM ESPERADO  {nome}"); falhas += 1; continue
        with open(caminho, encoding="utf-8") as f: esperado = f.read()
        if rc == 0 and saida == esperado:
            print(f"OK            {nome}")
        else:
            falhas += 1
            print(f"FALHOU        {nome} (exit={rc})")
            print(f"  esperado: {esperado!r}")
            print(f"  obtido:   {saida!r}")
    total = len(resultados)
    print(f"\n{total - falhas}/{total} testes passaram.")
    return 1 if falhas else 0

if __name__ == "__main__":
    sys.exit(main())
