#!/bin/sh
R=/tmp/res-f5g.txt; : > $R
cd /tmp/provas
rm -f p3fn-uinput.propria
wget -q http://10.0.2.2:8899/provas/p3fn-uinput.propria
/opt/propria/propria-c /tmp/provas/p3fn-uinput.propria >> $R 2>&1
echo "FIM-F5G" >> $R
