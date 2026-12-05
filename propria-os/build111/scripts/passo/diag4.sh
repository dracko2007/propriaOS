#!/bin/sh
# diag4.sh - testa a CLI do logs.py como a sessao chamaria e
# procura erros da sessao do desktop.
D=/opt/propria/dados
R=/tmp/res-diag4.txt
{
echo "== CLI direta (como o wrapper da sessao)"
python3 /opt/propria/sistema/logs.py registrar desktop bandeja-som clique abrir-lista; echo "RC=$?"
tail -3 $D/.sistema/logs/$(date +%F).log
echo "== logs de apps/sessao em /tmp/apps"
ls /tmp/apps/ 2>/dev/null
grep -l . /tmp/apps/*.log 2>/dev/null | head -3
echo "== o arquivo da sessao em execucao tem a chamada?"
grep -c "abrir-lista" /opt/propria/apps/desktop_sessao.propria
grep -n "registrar_log" /opt/propria/apps/desktop_sessao.propria | head -20
echo "DIAG4-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-diag4.txt
