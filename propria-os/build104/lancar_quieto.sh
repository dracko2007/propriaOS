#!/bin/sh
# espera janela de memoria (host partilhado entre frentes) e lanca 1x
i=0
while [ $i -lt 66 ]; do
  AV=$(free -m | awk '/^Mem:/ {print $7}')
  echo "disponivel=${AV}MB (checagem $i)"
  [ "$AV" -ge 4200 ] && break
  i=$((i + 1)); sleep 45
done
cd /home/hatch/workspace/propria-os/build104
rm -f 911-*.png logs/qemu-cw.err
exec python3 -u testar_crash104.py wifi
