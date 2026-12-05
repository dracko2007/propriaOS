#!/bin/sh
# estado4.sh - conferencias pos-aplicacao da build111.
D=/opt/propria/dados
R=/tmp/res-estado4.txt
{
echo "== versoes no registro"
for c in motor desktop apps shell servicos; do printf '%s=' $c; cat /opt/propria/componentes/$c/versao.txt; done
echo "== boots-falhos"
cat $D/.sistema/boots-falhos
echo "== aguardando-boot-ok existe?"
ls $D/.sistema/aguardando-boot-ok 2>&1
echo "== diretorio de logs"
ls -l $D/.sistema/logs/
echo "== eventos verificar"
python3 /opt/propria/sistema/evento.py verificar
echo "== ancoras logs-dia"
grep -a 'logs-dia' $D/.sistema/eventos.log
echo "== grep do segredo nos logs (nao pode achar)"
grep -r 'SEGREDO-QUE-NAO-PODE-SAIR111' $D/.sistema/logs/ 2>/dev/null; echo "grep-rc=$?"
echo "== ota.log (cauda)"
tail -3 $D/.sistema/ota.log
echo "== log do dia (inteiro)"
cat $D/.sistema/logs/$(date +%F).log
echo "ESTADO4-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-estado4.txt
