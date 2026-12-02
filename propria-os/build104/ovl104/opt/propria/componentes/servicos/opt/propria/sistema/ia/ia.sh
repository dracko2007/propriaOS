#!/bin/sh
# ia.sh - Nucleo IA Propria (Etapa 11): sobe o servico de modelo local.
# Lancado ao fim do 40-midia.start (starter da imagem), pelo padrao das
# Etapas 6/7/8: starters novos nao entram na fila do 'local' nesta base.
# - Binario: /opt/propria/sistema/ia/llama-server (llama.cpp, estatico).
# - Modelo: dados/.sistema/ia/modelo.gguf - NAO vai no pacote OTA;
#   chega pelo instalar-modelo.sh (download do HuggingFace) ou copia
#   manual. Sem modelo, o servico nao sobe e o comando 'ia' do shell
#   responde com a instrucao - nada trava.
# - Porta 8084, LAN-only pelo nft (componente servicos).
# - Na subida: (re)indexa o RAG se o indice faltar ou os documentos
#   forem mais novos que ele.
# - Laco diario: no dia IA_DIA_REAJUSTE (padrao 1) roda o reajuste
#   mensal (reajuste-mensal.sh) - coleta/regeneracao aqui; o treino
#   QLoRA em si e trabalho da GPU do aparelho (ver NUCLEO-IA.md).
DADOS=/opt/propria/dados
IA_DIR=$DADOS/.sistema/ia
LOG=$IA_DIR/ia.log
BIN=/opt/propria/sistema/ia/llama-server
MODELO=$IA_DIR/modelo.gguf
mkdir -p "$IA_DIR" "$DADOS/documentos"
exec >>"$LOG" 2>&1
echo "[ia] $(date) verificando Nucleo IA..."
if [ ! -x "$BIN" ]; then
  echo "[ia] llama-server ausente em $BIN - servico nao iniciado"
  exit 0
fi
if [ ! -f "$MODELO" ]; then
  echo "[ia] modelo ausente ($MODELO) - rode: sh /opt/propria/sistema/ia/instalar-modelo.sh"
  exit 0
fi
if ! grep -qs 'llama-server' /proc/[0-9]*/cmdline 2>/dev/null; then
  LD_LIBRARY_PATH=/opt/propria/sistema/ia/lib nohup "$BIN" -m "$MODELO" --host 0.0.0.0 --port 8084 -c 4096 --threads 4 \
    >>"$IA_DIR/llama-server.log" 2>&1 &
  echo "[ia] llama-server iniciado na porta 8084 (modelo: $MODELO)"
else
  echo "[ia] llama-server ja em execucao"
fi
# (Re)indexacao do RAG: indice ausente ou documento mais novo que ele.
INDICE=$IA_DIR/indice.json
if [ ! -f "$INDICE" ] || [ -n "$(find $DADOS/documentos /opt/propria/ia-docs -newer "$INDICE" -type f 2>/dev/null | head -1)" ]; then
  python3 /opt/propria/sistema/ia/ia.py indexar >>"$LOG" 2>&1 || echo "[ia] indexacao falhou"
fi
# Laco do reajuste mensal (guarda anti-duplicidade por /proc).
if ! grep -qs 'reajuste-mensal.sh' /proc/[0-9]*/cmdline 2>/dev/null; then
  nohup /bin/sh -c 'while true; do DIA=$(date +%d); if [ "$DIA" = "${IA_DIA_REAJUSTE:-01}" ] || [ "$DIA" = "1" ]; then PROPRIA_BASE_DADOS=/opt/propria/dados sh /opt/propria/sistema/ia/reajuste-mensal.sh >> /opt/propria/dados/.sistema/ia/reajuste.log 2>&1; fi; sleep 86400; done' >/dev/null 2>&1 &
  echo "[ia] verificador de reajuste mensal iniciado (ciclo diario)"
fi
echo "[ia] fim da verificacao"
