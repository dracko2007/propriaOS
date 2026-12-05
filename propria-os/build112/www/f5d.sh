#!/bin/sh
# f5d (root): P3 completa - FN autonoma via uinput e as
# teclas reais via sendkey do host (marcador em arquivo).
R=/tmp/res-f5d.txt; : > $R
P=/opt/propria/propria-c
cd /tmp/provas
for f in p3fn-uinput.propria p3m-entrada.propria; do wget -q http://10.0.2.2:8899/provas/$f; done
modprobe uinput 2>/dev/null
echo "== P3FN" >> $R
$P /tmp/provas/p3fn-uinput.propria >> $R 2>&1
echo "== P3M" >> $R
rm -f /tmp/p3-pronto.txt
$P /tmp/provas/p3m-entrada.propria > /tmp/p3m.out 2>&1 &
i=0; while [ $i -lt 30 ]; do [ -e /tmp/p3-pronto.txt ] && break; sleep 2; i=$((i+1)); done
echo "P3-PRONTO" >> $R
sleep 70
cat /tmp/p3m.out >> $R
echo "FIM-F5D" >> $R
