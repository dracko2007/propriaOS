#!/bin/sh
# diag6.sh - cauda do log da sessao do desktop.
R=/tmp/res-diag6.txt
{
echo "== /var/log/desktop.log (ultimas 30 linhas)"
tail -30 /var/log/desktop.log
echo "DIAG6-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-diag6.txt
