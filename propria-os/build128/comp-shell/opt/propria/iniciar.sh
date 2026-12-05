#!/bin/sh
# Propria OS: o console roda o shell em Propria em laco.
# O shell executado e o do componente 'shell' ja sombreado no boot
# pelo 02-componentes.start (disco de dados vence a imagem); sem
# componente no disco de dados, vale o shell da imagem. Se o shell
# sair (comando 'sair' ou um erro), ele simplesmente reinicia - nao ha
# queda para shell root sem senha neste console.
#
# build126 (Frente 10): TODA saida do shell fica registrada em
# dados/.sistema/console.log (hora, tty, codigo de saida e
# duracao). Ate a v24, uma morte do shell era invisivel: o log
# do dia so mostrava o "inicio" seguinte, sem dizer se a saida
# foi limpa ('sair', rc=0), um sinal (SIGHUP=129, SIGSEGV=139,
# SIGKILL=137 - falta de memoria) ou um erro. E saidas rapidas
# em rajada ganham ESPERA CRESCENTE (2s -> 10s -> 30s -> 60s):
# nada mais de renascer de 2 em 2 segundos em silencio.
cd /opt/propria || exit 1
clear 2>/dev/null
# Assistente de primeira inicializacao: nao ha senha de fabrica.
# Se o disco de dados esta montado e a senha ainda nao foi definida
# (marca .config/senha-definida ausente), o assistente roda antes do
# primeiro prompt e cria a senha de todos os servicos.
if [ ! -f /opt/propria/dados/.config/senha-definida ]; then
  n=0
  while [ $n -lt 30 ] && ! mountpoint -q /opt/propria/dados; do
    sleep 1
    n=$((n + 1))
  done
  if mountpoint -q /opt/propria/dados && [ ! -f /opt/propria/dados/.config/senha-definida ]; then
    /opt/propria/sistema/assistente-senha.sh
  fi
fi
LOG=/opt/propria/dados/.sistema/console.log
TTY=$(tty 2>/dev/null || echo "?")
RAPIDAS=0
while true; do
  INI=$(date +%s)
  ./propria-c sistema/propria_os.propria
  RC=$?
  FIM=$(date +%s)
  DUR=$((FIM - INI))
  mkdir -p /opt/propria/dados/.sistema 2>/dev/null
  echo "$(date '+%Y-%m-%d %H:%M:%S') tty=$TTY rc=$RC duracao=${DUR}s" >> "$LOG" 2>/dev/null
  if [ "$DUR" -lt 5 ]; then
    RAPIDAS=$((RAPIDAS + 1))
  else
    RAPIDAS=0
  fi
  ESPERA=2
  if [ "$RAPIDAS" -ge 5 ]; then
    ESPERA=60
  elif [ "$RAPIDAS" -ge 3 ]; then
    ESPERA=30
  elif [ "$RAPIDAS" -ge 1 ]; then
    ESPERA=10
  fi
  echo ""
  echo "Shell Propria encerrado - reiniciando em ${ESPERA} segundos..."
  sleep $ESPERA
  clear 2>/dev/null
done
