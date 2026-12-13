#!/bin/sh
# instalar-modelo.sh - baixa um modelo GGUF para o disco de
# dados (o modelo NAO viaja no pacote OTA: trocar de modelo nao
# pode exigir reinstalar o servico).
#
# Padrao desde a build122 (item 7, pedido do dono): Qwen3-1.7B
# oficial da Qwen no HuggingFace. ATENCAO ao formato: para o
# 1.7B a Qwen publica SOMENTE o Q8_0 (1.834.426.016 bytes,
# ~1,8 GB) - NAO existe Q4_K_M oficial deste modelo (os repos
# GGUF da Qwen dos pequenos so trazem Q8_0). Quantizacao menor
# so de terceiros, e o padrao do sistema e a fonte oficial.
#
# build124 (Frente 4 - gestao de modelos): o script generalizou.
# Quem manda e o ambiente:
#   IA_MODELO_URL     a URL do .gguf (padrao: o Qwen3-1.7B)
#   IA_MODELO_NOME    o nome do arquivo em modelos/ (padrao:
#                     Qwen3-1.7B-Q8_0.gguf)
#   IA_MODELO_ROTULO  o nome legivel p/ o .info (padrao:
#                     "Qwen3-1.7B (Q8_0)")
#   IA_MODELO_ATIVAR=1  ao terminar, o modelo baixado vira o
#                     ATIVO (symlink do modelo.gguf + info).
#                     Sem a variavel, ele so entra na estante.
#   IA_MODELO_SUBSTITUIR=1  baixa de novo mesmo se o arquivo
#                     ja estiver na estante (o "Trocar" do app).
#   IA_MODELO_BYTES   os bytes esperados do modelo (build141:
#                     o app passa do registro do catalogo); o
#                     script os grava como LINHA 3 do
#                     download-atual.txt, e o progresso do app
#                     le nome (linha 2) e total (linha 3) DESSE
#                     arquivo - fonte unica, a mesma do
#                     download real. Sem a variavel, a linha 3
#                     vai vazia e o app mostra so os MB.
# O download mora em dados/.sistema/ia/modelos/ (a estante da
# gestao de modelos do ia.py); o ativo continua sendo o
# modelo.gguf (symlink). Para o app acompanhar: durante o
# download existe download-atual.txt (linha 1 = o .tmp, linha
# 2 = o rotulo, linha 3 = os bytes esperados); no fim,
# download.fim ("ok" ou "erro") e o download-atual.txt
# some. O arquivo baixado e conferido pela
# assinatura GGUF antes de entrar na estante - download
# corrompido nao vira "modelo".
# No R620 do usuario, modelos 7-14B entram pelo mesmo caminho.
DADOS="${PROPRIA_BASE_DADOS:-/opt/propria/dados}"
IA_DIR="$DADOS/.sistema/ia"
DEST="$IA_DIR/modelo.gguf"
INFO="$IA_DIR/modelo-info.txt"
MODELOS="$IA_DIR/modelos"
URL="${IA_MODELO_URL:-https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/resolve/main/Qwen3-1.7B-Q8_0.gguf}"
NOME="${IA_MODELO_NOME:-Qwen3-1.7B-Q8_0.gguf}"
ROTULO="${IA_MODELO_ROTULO:-Qwen3-1.7B (Q8_0)}"
mkdir -p "$MODELOS"

falhar() {
  echo "erro" > "$IA_DIR/download.fim"
  rm -f "$IA_DIR/download-atual.txt"
  echo "instalar-modelo: $1" >&2
  exit 1
}

ativar() {
  ln -sf "$MODELOS/$NOME" "$DEST"
  cp "$MODELOS/$NOME.info" "$INFO"
  echo "modelo ativo: $ROTULO"
}

concluir() {
  echo "ok" > "$IA_DIR/download.fim"
  rm -f "$IA_DIR/download-atual.txt"
}

# Ja esta na estante? Entao nao baixa de novo (a troca pelo
# padrao, com SUBSTITUIR=1, e a unica que forca).
if [ -f "$MODELOS/$NOME" ] && [ "${IA_MODELO_SUBSTITUIR:-}" != "1" ]; then
  echo "modelo ja esta nesta maquina: $NOME"
  if [ "${IA_MODELO_ATIVAR:-}" = "1" ]; then
    printf '%s\n%s\n' "$ROTULO" "$URL" > "$MODELOS/$NOME.info"
    ativar
  fi
  concluir
  exit 0
fi

printf '%s\n%s\n%s\n' "$MODELOS/$NOME.tmp" "$ROTULO" "${IA_MODELO_BYTES:-}" > "$IA_DIR/download-atual.txt"
rm -f "$IA_DIR/download.fim"
echo "baixando modelo de: $URL"
if ! wget -O "$MODELOS/$NOME.tmp" "$URL" 2>/dev/null; then
  if ! curl -L -o "$MODELOS/$NOME.tmp" "$URL" 2>/dev/null; then
    rm -f "$MODELOS/$NOME.tmp"
    falhar "o download falhou (rede?)"
  fi
fi
# Conferencia seca: os 4 primeiros bytes de um GGUF de verdade
# sao a assinatura "GGUF". Pagina de erro salva como modelo
# nao entra na estante.
if [ "$(head -c 4 "$MODELOS/$NOME.tmp" 2>/dev/null)" != "GGUF" ]; then
  rm -f "$MODELOS/$NOME.tmp"
  falhar "o arquivo baixado nao e um modelo GGUF"
fi
mv "$MODELOS/$NOME.tmp" "$MODELOS/$NOME"
printf '%s\n%s\n' "$ROTULO" "$URL" > "$MODELOS/$NOME.info"
if [ "${IA_MODELO_ATIVAR:-}" = "1" ]; then
  ativar
fi
concluir
ls -la "$MODELOS/$NOME"
echo "modelo na estante: $ROTULO. O servico e sob demanda:"
echo "sobe na primeira pergunta (shell 'ia' ou o app IA Propria)."
