#!/bin/sh
# f2a (root, Terminal do desktop): conf -> repo v11 local e
# 'atualizar' pelo shell do produto (canal assinado).
R=/tmp/res-f2a.txt; : > $R
printf 'repositorio=http://10.0.2.2:8899/v11\n' > /opt/propria/dados/.config/atualizar.conf
echo "CONF ok" >> $R
cd /opt/propria && printf 'atualizar\nsair\n' | ./propria-c sistema/propria_os.propria > /tmp/atu.log 2>&1
echo "ATU rc=$?" >> $R
echo "PENDENTES:" >> $R
ls /opt/propria/dados/.sistema/pendentes/ >> $R 2>&1
tail -4 /tmp/atu.log >> $R
echo "FIM-F2A" >> $R
