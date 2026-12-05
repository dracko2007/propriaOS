#!/bin/sh
# f3c (root): repete a P5B (programa corrigido) e a captura
# de uevent da P4 (disparo com printf, sem newline).
R=/tmp/res-f3c.txt; : > $R
P=/opt/propria/propria-c
cd /tmp/provas
wget -q -N http://10.0.2.2:8899/provas/p5b-expandir.propria
wget -q -N http://10.0.2.2:8899/provas/p3-entrada.propria
echo "== P5B-2" >> $R
printf 'sys-antes=' >> $R; cat /sys/class/block/sdb1/size >> $R
printf 'fs-antes=' >> $R; dumpe2fs -h /dev/sdb1 2>/dev/null | grep -i 'block count' >> $R
$P /tmp/provas/p5b-expandir.propria /dev/sdb sdb1 >> $R 2>&1
printf 'sys-depois=' >> $R; cat /sys/class/block/sdb1/size >> $R
resize2fs /dev/sdb1 >> $R 2>&1
printf 'fs-depois=' >> $R; dumpe2fs -h /dev/sdb1 2>/dev/null | grep -i 'block count' >> $R
python3 /tmp/gptcheck.py >> $R 2>&1
echo "== P4-UEVENT-2" >> $R
$P /tmp/provas/p4-rede.propria > /tmp/p4b.out 2>&1 &
i=0; while [ $i -lt 40 ]; do grep -q PRONTO-UEVENT /tmp/p4b.out 2>/dev/null && break; sleep 3; i=$((i+1)); done
printf 'change' > /sys/class/net/lo/uevent
sleep 5
printf 'change' > /sys/class/net/eth0/uevent
wait
cat /tmp/p4b.out >> $R
echo "FIM-F3C" >> $R
