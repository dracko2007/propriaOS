#!/bin/sh
# conf4.sh - liga/desliga o logs.conf e conta linhas de desktop.
# uso no guest: conf4.sh nao|sim|conta  (vem pelo nome do passo)
D=/opt/propria/dados
R=/tmp/res-conf4.txt
{
echo "== acao: $ACAO_CONF"
if [ "$ACAO_CONF" = "nao" ]; then
  printf 'registrar_desktop = nao\n' > $D/.config/logs.conf
  cat $D/.config/logs.conf
fi
if [ "$ACAO_CONF" = "sim" ]; then
  rm -f $D/.config/logs.conf
  echo "logs.conf removido"
fi
echo "== linhas de desktop hoje"
grep -c ' | desktop | ' $D/.sistema/logs/$(date +%F).log
echo "CONF4-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-conf4.txt
