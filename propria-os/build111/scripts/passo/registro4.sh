#!/bin/sh
# registro4.sh - o registro de versoes mantido pelo OTA em dados.
D=/opt/propria/dados
R=/tmp/res-registro4.txt
{
echo "== dados/.sistema/componentes"
for c in motor desktop apps shell servicos; do printf '%s=' $c; cat $D/.sistema/componentes/$c/versao.txt 2>/dev/null || echo "(sem)"; done
echo "== historico de manifestos"
ls $D/.sistema/historico/ 2>/dev/null; cat $D/.sistema/ultimo-manifesto.txt 2>/dev/null
echo "REGISTRO4-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-registro4.txt
