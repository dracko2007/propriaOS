#!/bin/sh
# Compila o motor nativo em C da Propria (v9.4).
# Uso: ./compilar.sh   -> gera ./propria-c
# Requer: OpenSSL (HTTP) e X11 (GUI v9.x) - cabecalhos e bibliotecas.
set -e
cd "$(dirname "$0")"
gcc -O2 -std=gnu11 -Wall $(pkg-config --cflags xft fontconfig freetype2 2>/dev/null) -o propria-c propria.c -lm -lssl -lcrypto -lX11 -lXft -lXrender -lXext -lfontconfig -lpng -ljpeg
echo "Motor C compilado: motor-c/propria-c"
./propria-c --versao
