#!/bin/sh
# f3d (root): discrimina o uevent - ouvinte Python x ouvinte
# Propria (ponte crua), mesmos disparos.
R=/tmp/res-f3d.txt; : > $R
cd /tmp/provas
rm -f p5b-expandir.propria p3-entrada.propria
wget -q http://10.0.2.2:8899/provas/p5b-expandir.propria
wget -q http://10.0.2.2:8899/provas/p3-entrada.propria
wget -q http://10.0.2.2:8899/provas/p4dbg.propria
wget -q -O /tmp/uevent-py.py http://10.0.2.2:8899/uevent-py.py
echo "== PY" >> $R
python3 /tmp/uevent-py.py > /tmp/py.out 2>&1 &
i=0; while [ $i -lt 20 ]; do grep -q PY-PRONTO /tmp/py.out 2>/dev/null && break; sleep 2; i=$((i+1)); done
printf 'change' > /sys/class/net/lo/uevent
wait
cat /tmp/py.out >> $R
echo "== DBG" >> $R
/opt/propria/propria-c /tmp/provas/p4dbg.propria > /tmp/dbg.out 2>&1 &
i=0; while [ $i -lt 20 ]; do grep -q DBG-PRONTO /tmp/dbg.out 2>/dev/null && break; sleep 2; i=$((i+1)); done
printf 'change' > /sys/class/net/lo/uevent
sleep 3
printf 'change' > /sys/class/net/eth0/uevent
wait
cat /tmp/dbg.out >> $R
echo "FIM-F3D" >> $R
