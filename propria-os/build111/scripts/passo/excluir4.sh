#!/bin/sh
# excluir4.sh - roda a manutencao e mostra o efeito da
# auto-exclusao pos-atualizacao.
D=/opt/propria/dados
R=/tmp/res-excluir4.txt
{
echo "== antes"
ls $D/.sistema/logs/
python3 /opt/propria/sistema/logs.py manutencao
echo "== depois"
ls $D/.sistema/logs/
echo "== logs-apagados no dia"
grep -a 'logs-apagados' $D/.sistema/logs/$(date +%F).log
echo "== corrente"
python3 /opt/propria/sistema/evento.py verificar
grep -a 'logs-apagados' $D/.sistema/eventos.log | tail -1
echo "EXCLUIR4-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-excluir4.txt
