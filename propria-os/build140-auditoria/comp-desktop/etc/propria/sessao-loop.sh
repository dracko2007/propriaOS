#!/bin/sh
# sessao-loop.sh - Propria OS (build119, desktop 9.4.7): o laco
# EXTERNO da sessao grafica. Quem lanca e o 90-desktop.start
# (componente servicos), uma vez por boot.
#
# Ate a build118, o 90-desktop.start lancava o xinit uma unica
# vez: quando o "Sair" do menu Iniciar matava o Xorg (o jeito de
# encerrar a sessao), o X NUNCA voltava - a maquina ficava no
# console ate o proximo reboot. Com a tela de login da build119,
# o desenho muda: este laco relanca o xinit sempre que ele
# encerra, e o xinitrc do X novo decide (sistema instalado +
# senha definida) mostrar a tela de login antes da sessao.
# "Sair" volta a ser logout de verdade, como no Debian.
while true; do
  xinit /etc/propria/xinitrc -- /usr/bin/Xorg :0 vt7 >> /var/log/desktop.log 2>&1
  echo "sessao-loop: X encerrou - relancando em 2s" >> /var/log/desktop.log
  sleep 2
done
