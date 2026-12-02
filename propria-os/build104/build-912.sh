#!/bin/sh
# Monta a imagem Propria OS 9.1.2 a partir do ovl104 (build104).
# Pre-condicao: ovl104 ja contem TODOS os componentes da 9.1.2
# (instalador corrigido + lote do desktop do build103 embutido +
# auditoria do build105 embutida). Gera ISO + completa pristine
# em ~/workspace/propria-os/ e imprime os sha256.
set -e
B=/home/hatch/workspace/propria-os/build104
R=/home/hatch/workspace/propria-os
cd "$B"
python3 build_apkovl.py apkovl90.tar.gz ovl104 "$B/propriaos-912.apkovl.tar.gz"
rm -f "$R/propria-os-9.1.2.iso"
xorriso -indev "$R/alpine-standard-3.21.9-x86_64.iso" \
        -outdev "$R/propria-os-9.1.2.iso" \
        -map "$B/propriaos-912.apkovl.tar.gz" /propriaos.apkovl.tar.gz \
        -boot_image isolinux keep
python3 build_combined104.py propria-os-9.1.2.iso propria-os-9.1.2-completa.img 2048
ls -la "$R/propria-os-9.1.2.iso" "$R/propria-os-9.1.2-completa.img"
sha256sum "$R/propria-os-9.1.2.iso" "$R/propria-os-9.1.2-completa.img"

# imagem de TESTE (staging semeado com senha-definida; NAO e produto)
PROPRIA_STAGING=/home/hatch/workspace/propria-os/build104/dadosdisco2-teste python3 build_combined104.py propria-os-9.1.2.iso build104/boot912.img 3072
ls -la boot912.img
