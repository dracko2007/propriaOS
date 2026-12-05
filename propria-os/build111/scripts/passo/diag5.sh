#!/bin/sh
# diag5.sh - processo da sessao, stdout dela e o corpo da funcao.
R=/tmp/res-diag5.txt
{
echo "== processo da sessao"
ps aux | grep -i "desktop" | grep -v grep
PID=$(pgrep -f desktop_sessao | head -1)
echo "PID=$PID"
ls -l /proc/$PID/fd/1 /proc/$PID/fd/2 2>/dev/null
echo "== corpo de ao_bandeja_abrir no arquivo em execucao"
sed -n '/funcao ao_bandeja_abrir/,/^}/p' /opt/propria/apps/desktop_sessao.propria
echo "DIAG5-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-diag5.txt
