#!/bin/sh
# captura-tecla.sh - Propria OS (build120): o que a tecla
# PrintScreen faz (ligacao no /etc/icewm/keys, componente
# desktop): abre a ferramenta de captura de tela. Roda na
# sessao grafica de quem apertou (o IceWM herda o DISPLAY).
mkdir -p /tmp/apps 2>/dev/null
cd /opt/propria 2>/dev/null || exit 0
[ -x ./propria-c ] || exit 0
nohup ./propria-c apps/captura.propria >>/tmp/apps/captura.log 2>&1 &
exit 0
