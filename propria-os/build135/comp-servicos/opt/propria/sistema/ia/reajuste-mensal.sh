#!/bin/sh
# reajuste-mensal.sh - Etapa 11f: reajuste periodico (mensal) do Nucleo IA.
# Roda NA MAQUINA DO USUARIO (Server, R620 + T4). O que ele faz:
#   1. reindexa o RAG com os documentos novos de dados/documentos/
#   2. regenera o dataset (Manual + exemplos + apps + documentos novos)
#   3. roda o QLoRA de atualizacao (treinar_lora.py) e guarda o adaptador
#      com carimbo de data em dados/.sistema/ia/adaptadores/AAAA-MM/
# No Propria OS, o disparo e pelo laco horario existente: o gancho em
# sistema/ia/ia.sh (lancado do 40-midia.start) chama este script quando
# o dia do mes bate com IA_DIA_REAJUSTE (padrao: 1) e ainda nao rodou
# neste mes (marca em dados/.sistema/ia/ultimo-reajuste.txt).
# A prova NESTE ambiente cobre os passos 1-2; o passo 3 e GPU do usuario.
set -e
DADOS="${PROPRIA_BASE_DADOS:-/opt/propria/dados}"
IA_DIR="$DADOS/.sistema/ia"
MARCA="$IA_DIR/ultimo-reajuste.txt"
MES="$(date +%Y-%m)"
[ -f "$MARCA" ] && [ "$(cat "$MARCA")" = "$MES" ] && { echo "reajuste de $MES ja feito"; exit 0; }
mkdir -p "$IA_DIR/adaptadores/$MES" "$DADOS/documentos"
echo "[reajuste $MES] 1/3 reindexando o RAG..."
python3 /opt/propria/sistema/ia/ia.py indexar || true
echo "[reajuste $MES] 2/3 regenerando o dataset..."
python3 /opt/propria/sistema/ia/gerar_dataset.py --saida "$IA_DIR/dataset-$MES.jsonl"
echo "[reajuste $MES] 3/3 QLoRA de atualizacao (GPU do aparelho)..."
if [ -n "$IA_TREINAR_CMD" ]; then
  sh -c "$IA_TREINAR_CMD" || echo "treino falhou - dataset guardado para a proxima tentativa"
else
  echo "IA_TREINAR_CMD nao definido: dataset regenerado em $IA_DIR/dataset-$MES.jsonl;"
  echo "rode o treino com: python3 treinar_lora.py --dataset $IA_DIR/dataset-$MES.jsonl --saida $IA_DIR/adaptadores/$MES"
fi
echo "$MES" > "$MARCA"
echo "[reajuste $MES] fim."
