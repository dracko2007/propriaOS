#!/bin/sh
# lancar112.sh <nome> <disco1> [disco2] - sobe o QEMU direto
# (sem processo-python segurando os sockets: monitor/serial/
# qmp ficam livres para o drv112). Boot pelo SeaBIOS/GRUB do
# disco instalado (sem -kernel).
NOME=$1; D1=$2; D2=$3
BASE=/home/hatch/workspace/propria-os/build112
rm -f $BASE/ser-$NOME.sock $BASE/mon-$NOME.sock $BASE/qmp-$NOME.sock
ARGS="-m 4096 -display none -vga std -usb -device usb-tablet
 -serial unix:$BASE/ser-$NOME.sock,server,nowait
 -monitor unix:$BASE/mon-$NOME.sock,server,nowait
 -qmp unix:$BASE/qmp-$NOME.sock,server,nowait
 -no-reboot -netdev user,id=net0,hostfwd=tcp::2225-:22
 -device e1000,netdev=net0
 -drive file=$D1,format=raw,if=ide,index=0"
if [ -n "$D2" ]; then
  ARGS="$ARGS -drive file=$D2,format=raw,if=ide,index=1"
fi
ARGS="$ARGS -boot order=c"
setsid nohup /home/hatch/workspace/tools/qemu $ARGS > $BASE/logs/qemu-$NOME.out 2>&1 < /dev/null &
echo "qemu $NOME pid $!"
