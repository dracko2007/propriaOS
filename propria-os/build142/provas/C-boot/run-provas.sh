#!/bin/sh
# Roda as 4 provas da frente C e grava tudo em resultado.txt.
AQUI=$(dirname "$0")
cd "$AQUI" || exit 1
{
  echo "=== PROVA (a) componentes.py incremental ==="
  python3 prova-componentes.py
  echo "rc(a)=$?"
  echo
  echo "=== PROVA (b) sintaxe sh -n e py_compile ==="
  sh prova-sintaxe.sh
  echo "rc(b)=$?"
  echo
  echo "=== PROVA (c) laco de espera do 00-dados (0,2 s, teto 15 s) ==="
  python3 prova-espera.py
  echo "rc(c)=$?"
  echo
  echo "=== PROVA (d) marca-boot.sh de verdade ==="
  sh prova-marca.sh
  echo "rc(d)=$?"
} 2>&1 | tee resultado.txt
