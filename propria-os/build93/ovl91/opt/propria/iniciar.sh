#!/bin/sh
# Propria OS 9.1: o console roda o shell em Propria em laco.
# O shell executado e o do componente 'shell' ja sombreado no boot
# pelo 02-componentes.start (disco de dados vence a imagem); sem
# componente no disco de dados, vale o shell da imagem. Se o shell
# sair (comando 'sair' ou um erro), ele simplesmente reinicia - nao ha
# queda para shell root sem senha neste console.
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
while true; do
  ./propria-c sistema/propria_os.propria
  echo ""
  echo "Shell Propria encerrado - reiniciando em 2 segundos..."
  sleep 2
  clear 2>/dev/null
done
