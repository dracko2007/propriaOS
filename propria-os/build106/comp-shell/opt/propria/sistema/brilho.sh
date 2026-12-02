#!/bin/sh
# Propria OS (build106) - brilho da tela via /sys/class/backlight.
# Uso: brilho.sh          -> imprime o brilho atual em % (ex.: "47")
#      brilho.sh +        -> sobe ~10% e imprime o novo %
#      brilho.sh -        -> desce ~10% e imprime o novo %
#      brilho.sh <0-100>  -> vai para a porcentagem pedida e a imprime
# Sem backlight, nao imprime nada e sai com erro discreto: quem
# chama (o desktop, a tecla FN) simplesmente nao mostra o controle.
# Chamado pelo desktop (popup de brilho) e pelas teclas
# XF86MonBrightnessUp/Down do IceWM - o MESMO caminho nos dois.
BL=""
for d in /sys/class/backlight/*; do
  [ -f "$d/brightness" ] && BL="$d" && break
done
[ -n "$BL" ] || exit 1
MAX=$(cat "$BL/max_brightness" 2>/dev/null || echo 0)
CUR=$(cat "$BL/brightness" 2>/dev/null || echo 0)
[ "$MAX" -gt 0 ] 2>/dev/null || exit 1
case "$1" in
  "") echo $((CUR * 100 / MAX)) ;;
  +|-)
    PASSO=$((MAX / 10)); [ "$PASSO" -lt 1 ] && PASSO=1
    if [ "$1" = "+" ]; then NOVO=$((CUR + PASSO)); else NOVO=$((CUR - PASSO)); fi
    [ "$NOVO" -gt "$MAX" ] && NOVO=$MAX
    [ "$NOVO" -lt 0 ] && NOVO=0
    echo "$NOVO" > "$BL/brightness" 2>/dev/null && echo $((NOVO * 100 / MAX))
    ;;
  *)
    P="$1"
    case "$P" in *[!0-9]*) exit 1 ;; esac
    NOVO=$((MAX * P / 100))
    echo "$NOVO" > "$BL/brightness" 2>/dev/null && echo "$P"
    ;;
esac
