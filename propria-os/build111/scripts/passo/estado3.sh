#!/bin/sh
# estado3.sh - estado do download OTA e dos pendentes.
D=/opt/propria/dados
R=/tmp/res-estado3.txt
{
echo "== /tmp/apps/atualizar.log"
cat /tmp/apps/atualizar.log 2>/dev/null
echo "== pendentes"
ls -l $D/.sistema/pendentes/ 2>/dev/null
cat $D/.sistema/pendentes/pendentes.json 2>/dev/null
echo "ESTADO3-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-estado3.txt
