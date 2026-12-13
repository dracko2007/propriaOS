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
# build143 (achado do dono no hardware real, 2026-12-13): o
# download morreu (reinicio) e deixou download-atual.txt +
# .tmp de 481 MB; o app confiava so no arquivo e ficou preso
# na tela "Baixando", sem botao de baixar nem de cancelar.
# Correcao em par app+script: a LINHA 4 do download-atual.txt
# e o PID deste script (o app confere se ele esta vivo e
# limpa estado morto; o botao Cancelar manda TERM neste
# PID), o trap de TERM/INT mata o wget/curl filho, limpa o
# .tmp e grava download.fim "cancelado", e wget/curl ganham
# timeout de rede parada (30 s sem resposta / 60 s abaixo de
# 1 KB/s) para um download engasgado falhar em vez de travar.
# O download mora em dados/.sistema/ia/modelos/ (a estante da
# gestao de modelos do ia.py); o ativo continua sendo o
# modelo.gguf (symlink). Para o app acompanhar: durante o
# download existe download-atual.txt (linha 1 = o .tmp, linha
# 2 = o rotulo, linha 3 = os bytes esperados, linha 4 = o
# PID); no fim, download.fim ("ok", "erro" ou "cancelado")
# e o download-atual.txt some. O arquivo baixado e conferido pela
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

# build143: cancelar de verdade. O wget/curl roda como filho
# guardado em $FILHO; TERM/INT (o botao Cancelar do app, ou
# um kill no terminal) mata o filho, limpa o .tmp e o estado,
# e grava "cancelado" para o app mostrar a mensagem certa.
# Morte sem trap (reboot, kill -9) quem limpa e o app, ao ver
# o PID da linha 4 morto.
FILHO=""
cancelar() {
  trap - TERM INT
  if [ -n "$FILHO" ]; then
    kill "$FILHO" 2>/dev/null
  fi
  rm -f "$MODELOS/$NOME.tmp" "$IA_DIR/download-atual.txt"
  echo "cancelado" > "$IA_DIR/download.fim"
  echo "instalar-modelo: download cancelado" >&2
  exit 1
}
trap cancelar TERM INT

# Roda o comando de download como filho vigiado (para o trap
# alcancar o processo certo) e devolve o codigo dele.
baixar() {
  "$@" &
  FILHO=$!
  wait "$FILHO"
  CODIGO=$?
  FILHO=""
  return $CODIGO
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

printf '%s\n%s\n%s\n%s\n' "$MODELOS/$NOME.tmp" "$ROTULO" "${IA_MODELO_BYTES:-}" "$$" > "$IA_DIR/download-atual.txt"
rm -f "$IA_DIR/download.fim"
echo "baixando modelo de: $URL"
# build143: timeout de rede parada nos dois caminhos. O -T do
# wget (BusyBox e GNU) corta espera de rede de 30 s; o curl
# corta conexao de 30 s e fluxo abaixo de 1 KB/s por 60 s.
# Download lento mas andando nao e cortado: nao ha teto total.
if ! baixar wget -T 30 -O "$MODELOS/$NOME.tmp" "$URL" 2>/dev/null; then
  if ! baixar curl -L --connect-timeout 30 --speed-limit 1024 --speed-time 60 -o "$MODELOS/$NOME.tmp" "$URL" 2>/dev/null; then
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
