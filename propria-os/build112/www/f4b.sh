#!/bin/sh
# f4b (root): com a v13 aplicada (constante quebrada), o
# passo BLKPG tem que FALHAR tratavel e o sistema seguir
# vivo; depois conf -> v14 (correcao so de texto) e atualiza.
R=/tmp/res-f4b.txt; : > $R
P=/opt/propria/propria-c
printf 'servicos=' >> $R; cat /opt/propria/dados/.sistema/componentes/servicos/versao.txt >> $R
printf 'HASHMOTOR ' >> $R; sha256sum /opt/propria/propria-c | cut -d' ' -f1 >> $R
grep -n "DISCO_BLKPG =" /opt/propria/modulos/disco.propria >> $R
mkdir -p /tmp/provas; cd /tmp/provas
for f in p5c-blkpg.propria p5b-expandir.propria crc32.propria; do wget -q http://10.0.2.2:8899/provas/$f; done
echo "== P5C-QUEBRADO" >> $R
$P /tmp/provas/p5c-blkpg.propria /dev/sdb >> $R 2>&1
echo "== P5B-QUEBRADO (a GPT grava; o aviso ao kernel falha)" >> $R
$P /tmp/provas/p5b-expandir.propria /dev/sdb sdb1 >> $R 2>&1
printf 'sys-apos-quebrado=' >> $R; cat /sys/class/block/sdb1/size >> $R
echo "SISTEMA-VIVO" >> $R
printf 'repositorio=http://10.0.2.2:8899/g14\n' > /opt/propria/dados/.config/atualizar.conf
cd /opt/propria && printf 'atualizar\nsair\n' | ./propria-c sistema/propria_os.propria > /tmp/atu.log 2>&1
echo "ATU rc=$?" >> $R
echo "PENDENTES:" >> $R
ls /opt/propria/dados/.sistema/pendentes/ >> $R 2>&1
echo "FIM-F4B" >> $R
