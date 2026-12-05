#!/bin/sh
# f3b (root): P3 evdev - o leitor fica de pe ate 45 s; o
# marcador P3-PRONTO no resultado avisa o host, que injeta
# as teclas pelo monitor QMP (sendkey).
R=/tmp/res-f3b.txt; : > $R
modprobe uinput 2>/dev/null
if [ -e /dev/uinput ]; then echo "UINPUT sim" >> $R; else echo "UINPUT nao" >> $R; fi
ls /dev/input/ | grep event >> $R
/opt/propria/propria-c /tmp/provas/p3-entrada.propria > /tmp/p3.out 2>&1 &
i=0; while [ $i -lt 30 ]; do grep -q PRONTO /tmp/p3.out 2>/dev/null && break; sleep 2; i=$((i+1)); done
echo "P3-PRONTO" >> $R
sleep 50
cat /tmp/p3.out >> $R
echo "FIM-F3B" >> $R
