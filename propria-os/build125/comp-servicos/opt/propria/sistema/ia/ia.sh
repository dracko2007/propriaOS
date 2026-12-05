#!/bin/sh
# ia.sh - Nucleo IA Propria (Etapa 11; build119: SOB DEMANDA).
# Lancado ao fim do 40-midia.start (starter da imagem), pelo padrao
# das Etapas 6/7/8.
#
# build119 (rodada do dono - lentidao): ate a 9.4.10 este script
# SUBIA o llama-server no boot, com o modelo carregado, e ainda
# reindexava o RAG - centenas de MB de RAM e CPU de carga na
# subida da sessao, mesmo sem ninguem usar a IA. O dono sentia o
# notebook fraco lento ate para digitar. A partir da 9.4.11 o
# servidor e SOB DEMANDA: quem sobe e a primeira consulta
# (ia.py garantir_servidor(), pelos comandos 'ia <pergunta>' e
# 'ia resumir' do shell). Este script agora SO arma o laco do
# reajuste mensal (um shell dormindo - custo desprezivel) e
# registra o estado no log.
#
# - Binario: /opt/propria/sistema/ia/llama-server (llama.cpp).
# - Modelo: dados/.sistema/ia/modelo.gguf - NAO vai no pacote
#   OTA; chega pelo instalar-modelo.sh ou copia manual. Sem
#   modelo, nada sobe (nem sob demanda) e o 'ia' responde com a
#   instrucao - nada trava.
# - Porta 8084, LAN-only pelo nft (componente servicos).
DADOS=/opt/propria/dados
IA_DIR=$DADOS/.sistema/ia
LOG=$IA_DIR/ia.log
mkdir -p "$IA_DIR" "$DADOS/documentos"
exec >>"$LOG" 2>&1
echo "[ia] $(date) Nucleo IA sob demanda (build119): o servidor so sobe na primeira consulta"
if [ ! -f "$IA_DIR/modelo.gguf" ]; then
  echo "[ia] modelo ausente - rode: sh /opt/propria/sistema/ia/instalar-modelo.sh"
fi
# Laco do reajuste mensal (guarda anti-duplicidade por /proc).
if ! grep -qs 'reajuste-mensal.sh' /proc/[0-9]*/cmdline 2>/dev/null; then
  nohup /bin/sh -c 'while true; do DIA=$(date +%d); if [ "$DIA" = "${IA_DIA_REAJUSTE:-01}" ]; then PROPRIA_BASE_DADOS=/opt/propria/dados sh /opt/propria/sistema/ia/reajuste-mensal.sh >> /opt/propria/dados/.sistema/ia/reajuste.log 2>&1; fi; sleep 86400; done' >/dev/null 2>&1 &
  echo "[ia] verificador de reajuste mensal iniciado (ciclo diario)"
fi
echo "[ia] fim da verificacao (sem subir o servidor)"
