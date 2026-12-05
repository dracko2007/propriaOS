#!/bin/sh
D=/opt/propria/dados
printf "registrar_desktop = nao\n" > $D/.config/logs.conf
R=/tmp/res-confnao4.txt
{ echo "conf gravado:"; cat $D/.config/logs.conf; echo "linhas desktop:"; grep -c " | desktop | " $D/.sistema/logs/$(date +%F).log; echo CONFNAO4-FIM; } > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-confnao4.txt
