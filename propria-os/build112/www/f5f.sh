#!/bin/sh
R=/tmp/res-f5f.txt; : > $R
wget -q -O /tmp/uinput-py2.py http://10.0.2.2:8899/uinput-py2.py
python3 /tmp/uinput-py2.py >> $R 2>&1
echo "FIM-F5F" >> $R
