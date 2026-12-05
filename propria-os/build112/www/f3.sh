#!/bin/sh
# f3 (root): registro v12, hash do motor e as provas
# P1/P2/P4/P5a/P5b. A P3 (evdev) roda a parte: precisa das
# teclas injetadas pelo host - ver f3b.sh.
R=/tmp/res-f3.txt; : > $R
P=/opt/propria/propria-c
echo "REGISTRO:" >> $R
for c in motor desktop apps shell servicos; do printf '%s=' $c >> $R; cat /opt/propria/dados/.sistema/componentes/$c/versao.txt >> $R; done
printf 'boots-falhos=' >> $R; cat /opt/propria/dados/.sistema/boots-falhos >> $R
/opt/propria/propria-c --versao >> $R
printf 'HASHMOTOR ' >> $R; sha256sum /opt/propria/propria-c | cut -d' ' -f1 >> $R
mkdir -p /tmp/provas; cd /tmp/provas
for f in p1-ponte.propria p3-entrada.propria p4-rede.propria p5a-loop.propria p5b-expandir.propria p5c-blkpg.propria crc32.propria; do wget -q http://10.0.2.2:8899/provas/$f; done
echo "PROVAS $(ls | wc -l)" >> $R
echo "== P1" >> $R
$P /tmp/provas/p1-ponte.propria >> $R 2>&1
echo "== P2" >> $R
mkdir -p /tmp/bl/intel_backlight
printf '937\n' > /tmp/bl/intel_backlight/max_brightness
printf '468\n' > /tmp/bl/intel_backlight/brightness
export PROPRIA_SYSFS_BRILHO=/tmp/bl/intel_backlight
printf 'le=' >> $R; sh /opt/propria/sistema/brilho.sh >> $R
printf 'mais=' >> $R; sh /opt/propria/sistema/brilho.sh + >> $R
printf 'arq=' >> $R; cat /tmp/bl/intel_backlight/brightness >> $R
printf 'def25=' >> $R; sh /opt/propria/sistema/brilho.sh 25 >> $R
printf 'arq=' >> $R; cat /tmp/bl/intel_backlight/brightness >> $R
unset PROPRIA_SYSFS_BRILHO
sh /opt/propria/sistema/brilho.sh > /dev/null 2>&1
echo "semblilho rc=$?" >> $R
echo "== P4" >> $R
$P /tmp/provas/p4-rede.propria > /tmp/p4.out 2>&1 &
P4PID=$!
i=0; while [ $i -lt 40 ]; do grep -q PRONTO-UEVENT /tmp/p4.out 2>/dev/null && break; sleep 3; i=$((i+1)); done
echo change > /sys/class/net/lo/uevent
wait $P4PID
cat /tmp/p4.out >> $R
echo "== P5A" >> $R
dd if=/dev/zero of=/tmp/backing.img bs=1M count=64 2>/dev/null
losetup /dev/loop0 /tmp/backing.img && echo "losetup ok" >> $R
$P /tmp/provas/p5a-loop.propria >> $R 2>&1
losetup -d /dev/loop0
echo "== P5B" >> $R
printf 'sys-antes=' >> $R; cat /sys/class/block/sdb1/size >> $R
printf 'fs-antes=' >> $R; dumpe2fs -h /dev/sdb1 2>/dev/null | grep -i 'block count' >> $R
$P /tmp/provas/p5b-expandir.propria /dev/sdb sdb1 >> $R 2>&1
printf 'sys-depois=' >> $R; cat /sys/class/block/sdb1/size >> $R
resize2fs /dev/sdb1 >> $R 2>&1
printf 'fs-depois=' >> $R; dumpe2fs -h /dev/sdb1 2>/dev/null | grep -i 'block count' >> $R
wget -q -O /tmp/gptcheck.py http://10.0.2.2:8899/gptcheck.py
python3 /tmp/gptcheck.py >> $R 2>&1
echo "FIM-F3" >> $R
