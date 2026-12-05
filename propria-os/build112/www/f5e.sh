#!/bin/sh
R=/tmp/res-f5e.txt; : > $R
wget -q -O /tmp/uinput-py.py http://10.0.2.2:8899/uinput-py.py
python3 /tmp/uinput-py.py >> $R 2>&1
echo "FIM-F5E" >> $R
