#!/bin/sh
# f3e (root): a P5B com o programa corrigido (buscado fresco
# pela f3d) + resize2fs + conferencia independente da GPT.
R=/tmp/res-f3e.txt; : > $R
P=/opt/propria/propria-c
echo "== P5B" >> $R
printf 'sys-antes=' >> $R; cat /sys/class/block/sdb1/size >> $R
printf 'fs-antes=' >> $R; dumpe2fs -h /dev/sdb1 2>/dev/null | grep -i 'block count' >> $R
$P /tmp/provas/p5b-expandir.propria /dev/sdb sdb1 >> $R 2>&1
printf 'sys-depois=' >> $R; cat /sys/class/block/sdb1/size >> $R
resize2fs /dev/sdb1 >> $R 2>&1
printf 'fs-depois=' >> $R; dumpe2fs -h /dev/sdb1 2>/dev/null | grep -i 'block count' >> $R
python3 /tmp/gptcheck.py >> $R 2>&1
echo "FIM-F3E" >> $R
