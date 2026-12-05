#!/bin/sh
# instalar-modelo.sh - baixa o modelo GGUF do Nucleo IA para o disco
# de dados (o modelo NAO viaja no pacote OTA: trocar de modelo nao
# pode exigir reinstalar o servico).
#
# Padrao desde a build122 (item 7, pedido do dono): Qwen3-1.7B
# oficial da Qwen no HuggingFace. ATENCAO ao formato: para o
# 1.7B a Qwen publica SOMENTE o Q8_0 (1.834.426.016 bytes,
# ~1,8 GB) - NAO existe Q4_K_M oficial deste modelo (os repos
# GGUF da Qwen dos pequenos so trazem Q8_0). Quantizacao menor
# so de terceiros, e o padrao do sistema e a fonte oficial.
# Antes (ate a build121): Qwen2.5-0.5B-Instruct Q4_K_M (~397 MB).
#
# Quem ja tem o modelo antigo NAO e forcado a trocar: sem
# IA_MODELO_SUBSTITUIR=1, um modelo.gguf existente e respeitado
# ("ja existe"). O app de conversa (IA Propria) oferece a troca
# com o botao proprio, que chama este script com a variavel.
# A troca grava tambem o modelo-info.txt (a URL de origem) -
# e por ele que o app sabe QUAL modelo esta no disco; instalacao
# antiga, sem o arquivo, e tratada como "modelo anterior".
#
# No R620 do usuario, IA_MODELO_URL pode apontar para um 7-14B
# para o uso diario (e os grandes sao so inferencia).
set -e
DADOS="${PROPRIA_BASE_DADOS:-/opt/propria/dados}"
DEST="$DADOS/.sistema/ia/modelo.gguf"
INFO="$DADOS/.sistema/ia/modelo-info.txt"
URL="${IA_MODELO_URL:-https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q8_0.gguf}"
mkdir -p "$DADOS/.sistema/ia"
if [ -f "$DEST" ] && [ "${IA_MODELO_SUBSTITUIR:-}" != "1" ]; then
  echo "modelo ja existe: $DEST"
  echo "(para trocar pelo padrao atual, rode com IA_MODELO_SUBSTITUIR=1)"
  exit 0
fi
echo "baixando modelo de: $URL"
wget -O "$DEST.tmp" "$URL" || curl -L -o "$DEST.tmp" "$URL"
mv "$DEST.tmp" "$DEST"
echo "$URL" > "$INFO"
ls -la "$DEST"
echo "modelo instalado (Qwen3-1.7B padrao build122). O servico e sob demanda:"
echo "sobe na primeira pergunta (shell 'ia' ou o app IA Propria)."
