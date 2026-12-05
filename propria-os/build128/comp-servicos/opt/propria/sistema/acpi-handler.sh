#!/bin/sh
# acpi-handler.sh - Propria OS (build119): reage aos eventos de
# hardware do acpid (tampa do notebook e botao de energia)
# conforme a secao Energia das Configuracoes, gravada em
# dados/.config/energia.conf:
#   tampa=nada|suspender|desligar      (padrao: suspender)
#   botao=perguntar|suspender|desligar|nada   (padrao: perguntar)
#
# Quem chama e o acpid, com os argumentos do evento
# (ex.: "button/lid LID close" / "button/power PBTN 00000080").
# Os modelos de evento vivem em sistema/acpi/events/ e sao
# copiados para /etc/acpi/events/ pelo drivers.sh (a raiz e
# RAM - a copia e refeita a cada boot em que os drivers estao
# habilitados).
#
# "perguntar" (so o botao de energia): o handler nao age so -
# deixa a marca /tmp/propria-pedir-energia e a SESSAO do
# desktop (que vigia a marca no tique de 1s) abre a janela de
# confirmacao na tela. Sem sessao grafica, a marca expira
# sozinha em 60s (a sessao apaga marcas velhas ao ler).
CONF=/opt/propria/dados/.config/energia.conf
TAMPA=suspender
BOTAO=perguntar
if [ -f "$CONF" ]; then
  V=$(sed -n 's/^tampa=//p' "$CONF" | head -1 | tr -d '[:space:]')
  [ -n "$V" ] && TAMPA=$V
  V=$(sed -n 's/^botao=//p' "$CONF" | head -1 | tr -d '[:space:]')
  [ -n "$V" ] && BOTAO=$V
fi
EVENTO="$1 $2 $3"
exec >> /opt/propria/dados/.sistema/acpi.log 2>&1
echo "[acpi] $(date) evento: $EVENTO (tampa=$TAMPA botao=$BOTAO)"
case "$EVENTO" in
  button/lid*close*)
    case "$TAMPA" in
      suspender) echo mem > /sys/power/state ;;
      desligar) poweroff ;;
      *) echo "[acpi] tampa fechada - acao: nada" ;;
    esac
    ;;
  button/power*)
    case "$BOTAO" in
      perguntar) touch /tmp/propria-pedir-energia ;;
      suspender) echo mem > /sys/power/state ;;
      desligar) poweroff ;;
      *) echo "[acpi] botao de energia - acao: nada" ;;
    esac
    ;;
esac
