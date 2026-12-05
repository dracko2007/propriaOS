#!/bin/sh
# f4c (root): com a v14 aplicada (texto corrigido), o mesmo
# passo BLKPG volta a funcionar - e o hash do motor tem que
# ser o MESMO de antes da quebra.
R=/tmp/res-f4c.txt; : > $R
P=/opt/propria/propria-c
printf 'servicos=' >> $R; cat /opt/propria/dados/.sistema/componentes/servicos/versao.txt >> $R
printf 'motor=' >> $R; cat /opt/propria/dados/.sistema/componentes/motor/versao.txt >> $R
printf 'boots-falhos=' >> $R; cat /opt/propria/dados/.sistema/boots-falhos >> $R
printf 'HASHMOTOR ' >> $R; sha256sum /opt/propria/propria-c | cut -d' ' -f1 >> $R
grep -n "DISCO_BLKPG =" /opt/propria/modulos/disco.propria >> $R
mkdir -p /tmp/provas; cd /tmp/provas
for f in p5c-blkpg.propria p5b-expandir.propria crc32.propria; do wget -q http://10.0.2.2:8899/provas/$f; done
wget -q -O /tmp/gptcheck.py http://10.0.2.2:8899/gptcheck.py
echo "== P5C-CORRIGIDO" >> $R
$P /tmp/provas/p5c-blkpg.propria /dev/sdb >> $R 2>&1
echo "== P5B-CORRIGIDO (a lacuna B inteira, 100% em Propria)" >> $R
printf 'sys-antes=' >> $R; cat /sys/class/block/sdb1/size >> $R
printf 'fs-antes=' >> $R; dumpe2fs -h /dev/sdb1 2>/dev/null | grep -i 'block count' >> $R
$P /tmp/provas/p5b-expandir.propria /dev/sdb sdb1 >> $R 2>&1
printf 'sys-depois=' >> $R; cat /sys/class/block/sdb1/size >> $R
resize2fs /dev/sdb1 >> $R 2>&1
printf 'fs-depois=' >> $R; dumpe2fs -h /dev/sdb1 2>/dev/null | grep -i 'block count' >> $R
python3 /tmp/gptcheck.py >> $R 2>&1
echo "FIM-F4C" >> $R
