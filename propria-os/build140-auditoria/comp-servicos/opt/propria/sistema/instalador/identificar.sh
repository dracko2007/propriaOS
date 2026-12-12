#!/bin/sh
# Propria OS 9.1.2 - identifica as particoes de um disco para as
# telas do instalador: o usuario precisa saber O QUE e cada
# particao antes de escolher (principalmente antes de encolher).
#
# Uso: identificar.sh <disco>   (ex.: identificar.sh sdb)
# Saida: uma linha por particao, campos separados por "|":
#   dev|MiB|fs|rotulo|livre_MiB|descricao
#   - fs/rotulo: do blkid (sem montar nada)
#   - livre_MiB: do dumpe2fs (so ext; "-" nos demais)
#   - descricao: para particoes Linux, o sistema que mora nela,
#     lido de /etc/os-release com a particao montada SOMENTE
#     LEITURA e com noload (nem o journal do ext e tocado; a
#     particao e desmontada em seguida). Para a ESP: "particao
#     de boot EFI". Para swap: "memoria virtual (swap)". Para
#     particao ext sem sistema: "sem sistema (dados)".
# Nada e escrito em disco nenhum: as montagens sao ro e o ponto
# de montagem e um diretorio temporario da RAM do live.

DISCO="$1"
MNT=/tmp/idpart-mnt
mkdir -p "$MNT"
# 9.1.2: se uma execucao anterior morreu no meio de uma montagem,
# o ponto pode ter ficado montado - limpa antes de comecar. A
# identificacao NUNCA deixa montagem ativa ao sair (cada montagem
# e desfeita com tentativa normal e, se preciso, preguicosa):
# montagem esquecida no disco-alvo segurava o disco e o kernel
# recusava a releitura da tabela na instalacao (EBUSY).
umount "$MNT" 2>/dev/null
umount -l "$MNT" 2>/dev/null

# build140 (auditoria 2.4): discos cujo nome termina em digito
# (nvme0n1, mmcblk0) nomeiam particoes com o sufixo p
# (nvme0n1p1, mmcblk0p1); os demais usam o numero direto (sda1).
case $DISCO in
  *[0-9]) padrao="^/dev/${DISCO}p[0-9]" ;;
  *)      padrao="^/dev/${DISCO}[0-9]" ;;
esac

blkid | grep "$padrao" | while IFS= read -r linha; do
  dev=$(echo "$linha" | cut -d: -f1)
  nome=$(basename "$dev")
  tipo=$(echo "$linha" | sed -n 's/.*TYPE="\([^"]*\)".*/\1/p')
  rotulo=$(echo "$linha" | sed -n 's/.*LABEL="\([^"]*\)".*/\1/p')
  setores=$(cat "/sys/class/block/$nome/size" 2>/dev/null || echo 0)
  mib=$((setores / 2048))
  livre="-"
  desc=""
  case "$tipo" in
    ext2|ext3|ext4)
      info=$(dumpe2fs -h "$dev" 2>/dev/null)
      bs=$(echo "$info" | sed -n 's/^Block size: *//p')
      fb=$(echo "$info" | sed -n 's/^Free blocks: *//p')
      if [ -n "$bs" ] && [ -n "$fb" ]; then
        livre=$((fb * bs / 1048576))
      fi
      if mount -o ro,noload -t ext4 "$dev" "$MNT" 2>/dev/null; then
        if [ -f "$MNT/etc/os-release" ]; then
          desc=$(sed -n 's/^PRETTY_NAME="\(.*\)"$/\1/p' \
                 "$MNT/etc/os-release" | head -1)
          if [ -z "$desc" ]; then
            desc=$(sed -n 's/^NAME="\(.*\)"$/\1/p' \
                   "$MNT/etc/os-release" | head -1)
          fi
          [ -z "$desc" ] && desc="sistema Linux"
        elif [ -d "$MNT/Windows/System32" ]; then
          desc="Windows"
        else
          desc="sem sistema (dados)"
        fi
        umount "$MNT" 2>/dev/null || umount -l "$MNT" 2>/dev/null
      fi
      ;;
    vfat)
      if mount -o ro "$dev" "$MNT" 2>/dev/null; then
        if [ -d "$MNT/EFI" ]; then
          desc="particao de boot EFI"
        else
          desc="dados (FAT)"
        fi
        umount "$MNT" 2>/dev/null || umount -l "$MNT" 2>/dev/null
      fi
      ;;
    swap)
      desc="memoria virtual (swap)"
      ;;
  esac
  echo "$nome|$mib|$tipo|$rotulo|$livre|$desc"
done
