#!/bin/sh
# brilho.sh - CASCA FINA (build112, shell 9.5.9).
# A logica do brilho migrou para Propria: a biblioteca
# /opt/propria/modulos/brilho.propria (componente servicos)
# le/escreve o sysfs pela ponte do motor 9.7, e o CLI
# /opt/propria/sistema/brilho.propria tem o contrato abaixo.
# Este script existe so para os chamadores historicos (as
# teclas XF86MonBrightness* do IceWM) e preserva o contrato:
#   sem argumento   -> imprime o percentual (sem %)
#   "+" / "-"       -> um passo e imprime o novo percentual
#   numero 0..100   -> define e imprime
#   sem backlight   -> nada na saida, exit 1
# Ajustar o brilho = editar a biblioteca (texto, via OTA).
saida=$(/opt/propria/propria-c /opt/propria/sistema/brilho.propria "$@" 2>/dev/null)
[ -n "$saida" ] || exit 1
printf '%s\n' "$saida"
