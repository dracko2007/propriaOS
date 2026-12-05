#!/bin/sh
# f3j (root): correcao das constantes NO TEXTO instalado
# (validacao rapida do conserto) e a P5B/P5C de novo.
R=/tmp/res-f3j.txt; : > $R
D=/opt/propria/modulos/disco.propria
sed -i 's/^seja DISCO_BLKPG = 4681.*/seja DISCO_BLKPG = 4713              # 0x1269 = _IO(0x12, 105)/' $D
sed -i 's/^seja DISCO_BLKGETSIZE64 = 2148037746.*/seja DISCO_BLKGETSIZE64 = 2148012658 # 0x80081272/' $D
grep -n "DISCO_BLKPG =\|DISCO_BLKGETSIZE64 =" $D >> $R
P=/opt/propria/propria-c
echo "== P5B-3" >> $R
printf 'sys-antes=' >> $R; cat /sys/class/block/sdb1/size >> $R
$P /tmp/provas/p5b-expandir.propria /dev/sdb sdb1 >> $R 2>&1
printf 'sys-depois=' >> $R; cat /sys/class/block/sdb1/size >> $R
resize2fs /dev/sdb1 >> $R 2>&1
printf 'fs-depois=' >> $R; dumpe2fs -h /dev/sdb1 2>/dev/null | grep -i 'block count' >> $R
python3 /tmp/gptcheck.py >> $R 2>&1
echo "== P5C" >> $R
$P /tmp/provas/p5c-blkpg.propria /dev/sdb >> $R 2>&1
echo "FIM-F3J" >> $R
