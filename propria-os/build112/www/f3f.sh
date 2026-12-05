#!/bin/sh
# f3f (root): P4S - uevent com sincronizacao por arquivo.
R=/tmp/res-f3f.txt; : > $R
cd /tmp/provas
rm -f p4s-uevent.propria
wget -q http://10.0.2.2:8899/provas/p4s-uevent.propria
rm -f /tmp/p4-pronto.txt
/opt/propria/propria-c /tmp/provas/p4s-uevent.propria > /tmp/p4s.out 2>&1 &
i=0; while [ $i -lt 30 ]; do [ -e /tmp/p4-pronto.txt ] && break; sleep 2; i=$((i+1)); done
echo "marcador i=$i" >> $R
printf 'change' > /sys/class/net/lo/uevent
sleep 4
printf 'change' > /sys/class/net/eth0/uevent
wait
cat /tmp/p4s.out >> $R
echo "FIM-F3F" >> $R
