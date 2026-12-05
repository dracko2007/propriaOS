#!/bin/sh
# f5b (root): estado QUEBRADO (servicos 9.4.12): o passo
# BLKPG tem que falhar tratavel, a GPT grava mas o kernel
# nao fica sabendo; sistema vivo; depois conf -> g16.
R=/tmp/res-f5b.txt; : > $R
P=/opt/propria/propria-c
printf 'servicos=' >> $R; cat /opt/propria/dados/.sistema/componentes/servicos/versao.txt >> $R
printf 'HASHMOTOR ' >> $R; sha256sum /opt/propria/propria-c | cut -d' ' -f1 >> $R
grep -n "DISCO_BLKPG =" /opt/propria/modulos/disco.propria >> $R
DEV=""; DNOME=""
for d in sda sdb; do if [ "$(cat /sys/class/block/$d/size 2>/dev/null)" = "4194304" ]; then DEV=/dev/$d; DNOME=${d}1; fi; done
echo "DEVPROVA $DEV $DNOME" >> $R
mkdir -p /tmp/provas; cd /tmp/provas
for f in p5c-blkpg.propria p5b-expandir.propria crc32.propria; do wget -q http://10.0.2.2:8899/provas/$f; done
echo "== P5C-QUEBRADO" >> $R
$P /tmp/provas/p5c-blkpg.propria $DEV >> $R 2>&1
echo "== P5B-QUEBRADO" >> $R
$P /tmp/provas/p5b-expandir.propria $DEV $DNOME >> $R 2>&1
printf 'sys-apos-quebrado=' >> $R; cat /sys/class/block/$DNOME/size >> $R
echo "SISTEMA-VIVO" >> $R
printf 'repositorio=http://10.0.2.2:8899/g16\n' > /opt/propria/dados/.config/atualizar.conf
cd /opt/propria && printf 'atualizar\nsair\n' | ./propria-c sistema/propria_os.propria > /tmp/atu.log 2>&1
echo "ATU rc=$?" >> $R
echo "PENDENTES:" >> $R
ls /opt/propria/dados/.sistema/pendentes/ >> $R 2>&1
echo "FIM-F5B" >> $R
