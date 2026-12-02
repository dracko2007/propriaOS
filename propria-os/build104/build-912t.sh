#!/bin/sh
set -e
B=/home/hatch/workspace/propria-os/build104
R=/home/hatch/workspace/propria-os
cd "$B"
python3 build_apkovl.py apkovl90.tar.gz ovl104t "$B/propriaos-912t.apkovl.tar.gz"
rm -f "$B/propria-os-9.1.2-teste.iso"
xorriso -indev "$R/alpine-standard-3.21.9-x86_64.iso" \
        -outdev "$B/propria-os-9.1.2-teste.iso" \
        -map "$B/propriaos-912t.apkovl.tar.gz" /propriaos.apkovl.tar.gz \
        -boot_image isolinux keep 2>/dev/null
PROPRIA_STAGING=$B/dadosdisco2-teste python3 build_combined104.py propria-os-9.1.2-teste.iso build104/boot912t.img 3072
ls -la "$B/boot912t.img"
echo BUILD-T-OK
