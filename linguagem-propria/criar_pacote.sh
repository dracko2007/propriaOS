#!/bin/sh
# Cria dist/propria: um unico arquivo executavel com a linguagem inteira.
# Uso: ./criar_pacote.sh  ->  depois: ./dist/propria programa.propria
set -e
cd "$(dirname "$0")"
rm -rf build_pacote dist
mkdir -p build_pacote dist
cp propria.py build_pacote/__main__.py
python3 -m zipapp build_pacote -p "/usr/bin/env python3" -o dist/propria
chmod +x dist/propria
rm -rf build_pacote
echo "Pacote criado: dist/propria ($(du -h dist/propria | cut -f1))"
./dist/propria --versao
