#!/bin/sh
# build110-terminal: monta a ISO do Terminal 9.1.3 a partir da
# arvore da Alpine 3.21.9 + apkovl proprio (mesma receita da
# build99/build99wifi: xorriso -as mkisofs com os parametros
# El Torito/isohybrid da ISO original, MBR template da Alpine).
# Uso: build_iso_term.sh <apkovl.tar.gz> <saida.iso>
set -e
BASE=/home/hatch/workspace/propria-os/build110-terminal
ALPINE=/home/hatch/workspace/propria-os/alpine-standard-3.21.9-x86_64.iso
ARVORE=$BASE/scratch/isotree
APKOVL=$1
SAIDA=$2
cp "$APKOVL" "$ARVORE/propriaos.apkovl.tar.gz"
~/workspace/tools/xorriso -as mkisofs \
  -V 'alpine-std 3.21.9 x86_64' \
  -o "$SAIDA" \
  -isohybrid-mbr --interval:local_fs:0s-15s:zero_mbrpt,zero_gpt:"$ALPINE" \
  -partition_cyl_align on -partition_offset 0 \
  -partition_hd_cyl 64 -partition_sec_hd 32 \
  --mbr-force-bootable -iso_mbr_part_type 0x00 \
  -c /boot/syslinux/boot.cat -b /boot/syslinux/isolinux.bin \
  -no-emul-boot -boot-load-size 4 -boot-info-table \
  -isohybrid-gpt-basdat -eltorito-alt-boot \
  -e /boot/grub/efi.img -no-emul-boot -boot-load-size 2880 \
  "$ARVORE"
rm -f "$ARVORE/propriaos.apkovl.tar.gz"
ls -l "$SAIDA"
