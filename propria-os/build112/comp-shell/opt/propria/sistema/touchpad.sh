#!/bin/sh
# Propria OS (build106) - liga/desliga o touchpad via xinput.
# Uso: touchpad.sh [alternar|ligar|desligar|estado]
# Imprime o estado resultante ("ligado"/"desligado"). Sem xinput
# ou sem touchpad, nao imprime nada e sai em silencio: a tecla FN
# vira um no-op em vez de um erro. Chamado pela tecla
# XF86TouchpadToggle do IceWM.
command -v xinput >/dev/null 2>&1 || exit 0
DEV=$(xinput list --name-only 2>/dev/null | grep -i -E "touchpad|synaptics|glidepoint|trackpad" | head -1)
[ -n "$DEV" ] || exit 0
PROP=$(xinput list-props "$DEV" 2>/dev/null | sed -n 's/.*Device Enabled (\([0-9]*\)):.*/\1/p' | head -1)
[ -n "$PROP" ] || exit 0
ATUAL=$(xinput list-props "$DEV" 2>/dev/null | grep "Device Enabled ($PROP):" | awk '{print $NF}')
acao="${1:-alternar}"
case "$acao" in
  alternar) if [ "$ATUAL" = "1" ]; then acao=desligar; else acao=ligar; fi ;;
esac
case "$acao" in
  ligar) xinput enable "$DEV" 2>/dev/null; echo "ligado" ;;
  desligar) xinput disable "$DEV" 2>/dev/null; echo "desligado" ;;
  estado) if [ "$ATUAL" = "1" ]; then echo "ligado"; else echo "desligado"; fi ;;
esac
