#!/bin/sh
D=/opt/propria/dados
rm -f $D/.config/logs.conf
R=/tmp/res-confsim4.txt
{ echo "conf removido"; echo "linhas desktop:"; grep -c " | desktop | " $D/.sistema/logs/$(date +%F).log; echo CONFSIM4-FIM; } > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-confsim4.txt
