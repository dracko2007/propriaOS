#!/bin/sh
# f5c (root): estado CORRIGIDO (servicos 9.4.13): P5C ok,
# P5B inteira (a lacuna B 100% em Propria) e a P3 (evdev).
R=/tmp/res-f5c.txt; : > $R
P=/opt/propria/propria-c
printf 'servicos=' >> $R; cat /opt/propria/dados/.sistema/componentes/servicos/versao.txt >> $R
printf 'motor=' >> $R; cat /opt/propria/dados/.sistema/componentes/motor/versao.txt >> $R
printf 'boots-falhos=' >> $R; cat /opt/propria/dados/.sistema/boots-falhos >> $R
printf 'HASHMOTOR ' >> $R; sha256sum /opt/propria/propria-c | cut -d' ' -f1 >> $R
grep -n "DISCO_BLKPG =" /opt/propria/modulos/disco.propria >> $R
DEV=""; DNOME=""
for d in sda sdb; do if [ "$(cat /sys/class/block/$d/size 2>/dev/null)" = "4194304" ]; then DEV=/dev/$d; DNOME=${d}1; fi; done
echo "DEVPROVA $DEV $DNOME" >> $R
mkdir -p /tmp/provas; cd /tmp/provas
for f in p5c-blkpg.propria p5b-expandir.propria p3-entrada.propria crc32.propria; do wget -q http://10.0.2.2:8899/provas/$f; done
wget -q -O /tmp/gptcheck.py http://10.0.2.2:8899/gptcheck.py
sed -i "s|/dev/sdb|$DEV|" /tmp/gptcheck.py
echo "== P5C-CORRIGIDO" >> $R
$P /tmp/provas/p5c-blkpg.propria $DEV >> $R 2>&1
echo "== P5B-CORRIGIDO" >> $R
printf 'sys-antes=' >> $R; cat /sys/class/block/$DNOME/size >> $R
printf 'fs-antes=' >> $R; dumpe2fs -h $DEV"1" 2>/dev/null | grep -i 'block count' >> $R
$P /tmp/provas/p5b-expandir.propria $DEV $DNOME >> $R 2>&1
printf 'sys-depois=' >> $R; cat /sys/class/block/$DNOME/size >> $R
resize2fs $DEV"1" >> $R 2>&1
printf 'fs-depois=' >> $R; dumpe2fs -h $DEV"1" 2>/dev/null | grep -i 'block count' >> $R
python3 /tmp/gptcheck.py >> $R 2>&1
echo "== P3" >> $R
modprobe uinput 2>/dev/null
if [ -e /dev/uinput ]; then echo "UINPUT sim" >> $R; else echo "UINPUT nao" >> $R; fi
$P /tmp/provas/p3-entrada.propria > /tmp/p3.out 2>&1 &
i=0; while [ $i -lt 30 ]; do grep -q PRONTO /tmp/p3.out 2>/dev/null && break; sleep 2; i=$((i+1)); done
echo "P3-PRONTO" >> $R
sleep 55
cat /tmp/p3.out >> $R
echo "FIM-F5C" >> $R
