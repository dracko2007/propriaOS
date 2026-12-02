#!/bin/sh
# Semeia o cache de kernel p/ a imagem dada (chave = md5 de
# path:size:mtime) a partir do par conhecido-bom c1f1f85b21e0.
IMG="$1"
CACHE=/home/hatch/workspace/propria-os/build104/kernel-cache
KEY=$(python3 -c "
import hashlib, os, sys
img = sys.argv[1]
st = os.stat(img)
print(hashlib.md5(('%s:%d:%d' % (img, st.st_size, int(st.st_mtime))).encode()).hexdigest()[:12])
" "$IMG")
cp "$CACHE/c1f1f85b21e0-vmlinuz" "$CACHE/$KEY-vmlinuz"
cp "$CACHE/c1f1f85b21e0-initramfs" "$CACHE/$KEY-initramfs"
chmod u+w "$CACHE/$KEY-vmlinuz" "$CACHE/$KEY-initramfs" 2>/dev/null
echo "SEED $IMG -> $KEY"
