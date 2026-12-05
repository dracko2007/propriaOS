#!/bin/sh
# f5a (root): conf -> g15 (a biblioteca quebrada, 2a volta
# da tese) e 'atualizar'.
R=/tmp/res-f5a.txt; : > $R
printf 'repositorio=http://10.0.2.2:8899/g15\n' > /opt/propria/dados/.config/atualizar.conf
echo "CONF ok" >> $R
cd /opt/propria && printf 'atualizar\nsair\n' | ./propria-c sistema/propria_os.propria > /tmp/atu.log 2>&1
echo "ATU rc=$?" >> $R
echo "PENDENTES:" >> $R
ls /opt/propria/dados/.sistema/pendentes/ >> $R 2>&1
echo "FIM-F5A" >> $R
