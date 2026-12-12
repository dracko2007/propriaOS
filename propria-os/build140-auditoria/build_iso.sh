#!/bin/sh
# build140-auditoria (FRENTE F, item 5.9 da auditoria da v32):
# receita UNICA e parametrizada da ISO do Propria OS, servindo
# as duas edicoes (principal e terminal). Generaliza a receita
# da build137-terminal/build_iso_term.sh (xorriso -as mkisofs
# com os parametros El Torito/isohybrid da ISO original da
# Alpine 3.21.9, MBR template da propria ISO), sem nenhum
# caminho absoluto de maquina de build.
#
# Variaveis de ambiente:
#   PROPRIA_RAIZ  raiz do projeto propria-os.
#                 Padrao relativo: a pasta pai deste script
#                 (build140-auditoria/ fica dentro da raiz).
#   XORRISO       executavel xorriso.
#                 Padrao: $PROPRIA_RAIZ/../tools/xorriso se
#                 existir; senao, "xorriso" do PATH.
#   ALPINE_ISO    ISO original da Alpine (template do MBR).
#                 Padrao: $PROPRIA_RAIZ/alpine-standard-3.21.9-x86_64.iso
#   EDICAO        principal | terminal. Padrao: principal.
#                 Muda so os padroes de ISOTREE e do rotulo.
#   ISOTREE       arvore da ISO ja montada (scratch/isotree).
#                 Padrao por edicao:
#                   principal: $PROPRIA_RAIZ/build-da-rodada/scratch/isotree
#                   terminal:  $PROPRIA_RAIZ/build137-terminal/scratch/isotree
#   ROTULO        rotulo de volume. Padrao: alpine-std 3.21.9 x86_64
#
# Uso:
#   build_iso.sh [--dry-run] <apkovl.tar.gz> <saida.iso>
#   --dry-run imprime os comandos sem executar nada.
#
# Compativel com sh POSIX / ash do BusyBox (sem arrays, sem
# [[ ]], sem funcoes locais com "local" fora de funcao).
# NAO rode a construcao nesta rodada: este script e a receita
# versionada para a proxima ISO nascer dos componentes atuais.

set -e

DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then
    DRY_RUN=1
    shift
fi
if [ $# -ne 2 ]; then
    echo "uso: $0 [--dry-run] <apkovl.tar.gz> <saida.iso>" >&2
    exit 2
fi
APKOVL=$1
SAIDA=$2

# Diretorio deste script, resolvido sem depender do cwd.
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)

PROPRIA_RAIZ=${PROPRIA_RAIZ:-"$SCRIPT_DIR/.."}
EDICAO=${EDICAO:-principal}
ALPINE_ISO=${ALPINE_ISO:-"$PROPRIA_RAIZ/alpine-standard-3.21.9-x86_64.iso"}
ROTULO=${ROTULO:-"alpine-std 3.21.9 x86_64"}

if [ -z "${XORRISO:-}" ]; then
    if [ -x "$PROPRIA_RAIZ/../tools/xorriso" ]; then
        XORRISO="$PROPRIA_RAIZ/../tools/xorriso"
    else
        XORRISO=xorriso
    fi
fi

case $EDICAO in
    principal)
        ISOTREE=${ISOTREE:-"$PROPRIA_RAIZ/build-da-rodada/scratch/isotree"}
        ;;
    terminal)
        ISOTREE=${ISOTREE:-"$PROPRIA_RAIZ/build137-terminal/scratch/isotree"}
        ;;
    *)
        echo "EDICAO invalida: $EDICAO (use principal ou terminal)" >&2
        exit 2
        ;;
esac

# imprimir_comando: no --dry-run, mostra; fora dele, executa.
run() {
    if [ "$DRY_RUN" = 1 ]; then
        printf '+ %s\n' "$*"
    else
        "$@"
    fi
}

if [ "$DRY_RUN" = 1 ]; then
    echo "# edicao=$EDICAO PROPRIA_RAIZ=$PROPRIA_RAIZ XORRISO=$XORRISO"
    echo "# ALPINE_ISO=$ALPINE_ISO ISOTREE=$ISOTREE ROTULO=$ROTULO"
fi

run cp "$APKOVL" "$ISOTREE/propriaos.apkovl.tar.gz"
run "$XORRISO" -as mkisofs \
  -V "$ROTULO" \
  -o "$SAIDA" \
  -isohybrid-mbr --interval:local_fs:0s-15s:zero_mbrpt,zero_gpt:"$ALPINE_ISO" \
  -partition_cyl_align on -partition_offset 0 \
  -partition_hd_cyl 64 -partition_sec_hd 32 \
  --mbr-force-bootable -iso_mbr_part_type 0x00 \
  -c /boot/syslinux/boot.cat -b /boot/syslinux/isolinux.bin \
  -no-emul-boot -boot-load-size 4 -boot-info-table \
  -isohybrid-gpt-basdat -eltorito-alt-boot \
  -e /boot/grub/efi.img -no-emul-boot -boot-load-size 2880 \
  "$ISOTREE"
run rm -f "$ISOTREE/propriaos.apkovl.tar.gz"
run ls -l "$SAIDA"
