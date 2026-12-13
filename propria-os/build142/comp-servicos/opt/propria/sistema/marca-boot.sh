#!/bin/sh
# marca-boot.sh - build142 (investigacao de boot): marcas de tempo
# por etapa do trecho PRE-LOGIN, no padrao de log do sistema
# (dados/.sistema/). Uso em cada starter /etc/local.d/*.start:
#
#   . /opt/propria/sistema/marca-boot.sh
#   marca_inicio 00-dados
#   ... corpo do starter ...
#   marca_fim 00-dados
#
# E no xinitrc, UMA vez, logo antes de lancar o app de login
# (etc/propria/xinitrc, antes da linha do ./propria-c
# apps/login_sessao.propria):
#
#   marca_login
#
# Cada linha gravada: "<uptime_s> <etapa> <inicio|fim|login> <dur_s>"
# O uptime vem de /proc/uptime (segundos desde o kernel), entao a
# PRIMEIRA marca (00-dados) ja embute kernel+initramfs+runlevels
# sysinit/boot: se ela nascer em 40 s, o problema e anterior ao
# local; se nascer em 6 s e o login so aparecer em 90 s, o tempo
# esta na fila do local e as marcas por etapa dizem onde.
# Antes de o disco de dados montar (so o 00-dados), a marca vai
# para /tmp/boot-tempos.log e o proprio 00-dados a anexa ao
# arquivo definitivo logo apos o mount.

BOOT_TEMPOS=/opt/propria/dados/.sistema/boot-tempos.log
MARCA_T0=""

_uptime() { cut -d' ' -f1 /proc/uptime 2>/dev/null || echo "?"; }

_boot_tempos_alvo() {
  if [ -d /opt/propria/dados/.sistema ] && mountpoint -q /opt/propria/dados 2>/dev/null; then
    echo "$BOOT_TEMPOS"
  else
    echo /tmp/boot-tempos.log
  fi
}

marca_inicio() {
  MARCA_T0=$(_uptime)
  echo "$MARCA_T0 $1 inicio" >> "$(_boot_tempos_alvo)" 2>/dev/null
}

marca_fim() {
  _agora=$(_uptime)
  _dur=$(awk -v a="$MARCA_T0" -v b="$_agora" 'BEGIN{printf "%.1f", b-a}' 2>/dev/null || echo "?")
  echo "$_agora $1 fim $_dur" >> "$(_boot_tempos_alvo)" 2>/dev/null
  # o 00-dados promove as marcas pre-mount para o arquivo real
  if [ "$1" = "00-dados" ] && [ -f /tmp/boot-tempos.log ]; then
    cat /tmp/boot-tempos.log >> "$BOOT_TEMPOS" 2>/dev/null
    rm -f /tmp/boot-tempos.log
  fi
}

marca_login() {
  echo "$(_uptime) LOGIN fim" >> "$BOOT_TEMPOS" 2>/dev/null
}
