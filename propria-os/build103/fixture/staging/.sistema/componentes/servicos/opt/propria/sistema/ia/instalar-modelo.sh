#!/bin/sh
# instalar-modelo.sh - baixa o modelo GGUF do Nucleo IA para o disco
# de dados (o modelo NAO viaja no pacote OTA: trocar de modelo nao
# pode exigir reinstalar o servico).
# Padrao (teste/prova): Qwen2.5-0.5B-Instruct Q4_K_M (~397 MB).
# No R620 do usuario, troque IA_MODELO_URL por um 7-14B Q4/Q5 para o
# uso diario (e os grandes 70B/235B-MoE sao so inferencia - ver
# NUCLEO-IA.md). Depois de baixar, rode: sh .../ia/ia.sh (ou reinicie).
set -e
DADOS="${PROPRIA_BASE_DADOS:-/opt/propria/dados}"
DEST="$DADOS/.sistema/ia/modelo.gguf"
URL="${IA_MODELO_URL:-https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf}"
mkdir -p "$DADOS/.sistema/ia"
if [ -f "$DEST" ]; then echo "modelo ja existe: $DEST"; exit 0; fi
echo "baixando modelo de: $URL"
wget -O "$DEST.tmp" "$URL" || curl -L -o "$DEST.tmp" "$URL"
mv "$DEST.tmp" "$DEST"
ls -la "$DEST"
echo "modelo instalado. O servico sobe no proximo boot ou com:"
echo "  sh /opt/propria/sistema/ia/ia.sh"
