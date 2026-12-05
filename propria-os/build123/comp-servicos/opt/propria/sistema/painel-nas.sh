#!/bin/sh
# painel-nas.sh - Propria OS (build122, item 5 da rodada do
# dono): a porta de entrada UNICA do Painel do NAS (File
# Browser, http://127.0.0.1:8082) para as sessoes graficas.
#
# Pedido do dono: "NAS nao e o painel" - usuario de terminal
# com acesso ao NAS abre o CONTEUDO (Arquivos do NAS, a midia
# compartilhada somente-leitura da porta 8081), NUNCA o painel
# de administracao. A sessao (desktop_sessao.propria) ja barra
# o painel para nao-root no escolher() (app_admin, build122);
# este wrapper e a SEGUNDA tranca, na porta do servico: quem
# nao for o dono (root) nao abre o painel nem lancando o
# comando na mao - a recusa fica registrada no log.
#
# O dono (root, na console) abre normalmente.
DADOS=/opt/propria/dados
LOG=$DADOS/.sistema/painel-nas.log

if [ "$(id -u 2>/dev/null)" != "0" ]; then
  # O registro e um rastro de cortesia (o log inviolavel do
  # sistema e o eventos.log): a tentativa de anexar NUNCA pode
  # vazar erro de shell para quem foi negado - dai a
  # sub-shell com o stderr descartado ANTES do >> (a ordem
  # dos redirecionamentos importa: ">> ... 2>/dev/null" na
  # mesma linha ainda imprime o erro, provado no aceite).
  ( echo "$(date '+%Y-%m-%d %H:%M:%S') painel-nas: NEGADO para o usuario $(id -un 2>/dev/null)" >> "$LOG" ) 2>/dev/null
  echo "Painel do NAS: so o dono do sistema abre o painel de administracao." >&2
  echo "Para ver os arquivos e a midia, use o app Arquivos do NAS." >&2
  exit 1
fi

# O dono abrindo cria o arquivo do rastro ja anexavel pelo
# grupo dos usuarios de terminal (664 root:propriausers) -
# sem isso, a primeira negacao nao conseguiria registrar.
if [ ! -f "$LOG" ]; then
  mkdir -p "$DADOS/.sistema" 2>/dev/null
  touch "$LOG" 2>/dev/null
  chgrp propriausers "$LOG" 2>/dev/null
  chmod 664 "$LOG" 2>/dev/null
fi

exec firefox-esr http://127.0.0.1:8082
