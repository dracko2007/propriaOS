#!/bin/sh
# dia4.sh - despeja o log do dia (para conferir os cliques).
D=/opt/propria/dados
R=/tmp/res-dia4.txt
{
echo "== log do dia (ultimas 25 linhas)"
tail -25 $D/.sistema/logs/$(date +%F).log
echo "DIA4-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-dia4.txt
