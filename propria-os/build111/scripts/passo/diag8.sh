#!/bin/sh
# diag8.sh - a chamada de inicio de sessao no arquivo em execucao.
R=/tmp/res-diag8.txt
{
echo "== registrar_sessao no arquivo"
grep -n "registrar_sessao\|desktop encerrado\|mostrar(barra)" /opt/propria/apps/desktop_sessao.propria
echo "== ultimas 8 linhas do arquivo"
tail -8 /opt/propria/apps/desktop_sessao.propria
echo "DIAG8-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-diag8.txt
