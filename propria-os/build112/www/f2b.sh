#!/bin/sh
# f2b (root): confere o registro pos-v11 e atualiza -> v12
# (o conjunto PREPARADO da build112, servido em /v12).
R=/tmp/res-f2b.txt; : > $R
echo "REGISTRO:" >> $R
for c in motor desktop apps shell servicos; do printf '%s=' $c >> $R; cat /opt/propria/componentes/$c/versao.txt >> $R; done
printf 'boots-falhos=' >> $R; cat /opt/propria/dados/.sistema/boots-falhos >> $R
printf 'repositorio=http://10.0.2.2:8899/v12\n' > /opt/propria/dados/.config/atualizar.conf
echo "CONF ok" >> $R
cd /opt/propria && printf 'atualizar\nsair\n' | ./propria-c sistema/propria_os.propria > /tmp/atu.log 2>&1
echo "ATU rc=$?" >> $R
echo "PENDENTES:" >> $R
ls /opt/propria/dados/.sistema/pendentes/ >> $R 2>&1
tail -4 /tmp/atu.log >> $R
echo "FIM-F2B" >> $R
