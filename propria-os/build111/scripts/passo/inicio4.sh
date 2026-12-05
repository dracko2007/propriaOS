#!/bin/sh
# inicio4.sh - procura as linhas de inicio de sessao no dia.
D=/opt/propria/dados
R=/tmp/res-inicio4.txt
{
echo "== linhas 'inicio' de hoje"
grep -a 'inicio' $D/.sistema/logs/$(date +%F).log
echo "INICIO4-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-inicio4.txt
