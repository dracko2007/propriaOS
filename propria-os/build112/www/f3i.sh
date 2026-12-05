#!/bin/sh
R=/tmp/res-f3i.txt; : > $R
wget -q -O /tmp/probe http://10.0.2.2:8899/probe
chmod +x /tmp/probe
/tmp/probe >> $R 2>&1
echo "FIM-F3I" >> $R
