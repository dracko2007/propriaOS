#!/bin/sh
# diag7.sh - procura erros Propria no log da sessao.
R=/tmp/res-diag7.txt
{
echo "== linhas com Erro/erro (sem ALSA/amixer)"
grep -a "rro" /var/log/desktop.log | grep -av "ALSA\|amixer\|snd_" | head -20
echo "== primeiras 15 linhas do log da sessao"
head -15 /var/log/desktop.log
echo "DIAG7-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-diag7.txt
