#!/bin/sh
# hora-aplicar.sh - Propria OS (build119): aplica o fuso horario
# persistido em dados/.config/hora.conf (chave fuso=Nome/Regiao,
# gravada pela secao Data e Hora das Configuracoes).
#
# A raiz do Propria OS e RAM (diskless): /etc/localtime NAO
# sobrevive ao boot. Por isso o fuso mora no disco de dados e
# este script o reaplica a cada boot (gancho no fim do
# 05-usuarios.start) e a cada mudanca (a secao Data e Hora o
# chama ao aplicar). A arvore de fusos (tzdata) viaja no
# componente servicos em /usr/share/zoneinfo.
#
# Sem hora.conf (ou com fuso invalido), nao mexe em nada: o
# sistema segue no padrao da imagem (UTC) - comportamento de
# antes da build119.
CONF=/opt/propria/dados/.config/hora.conf
ZONAS=/usr/share/zoneinfo
[ -f "$CONF" ] || exit 0
FUSO=$(sed -n 's/^fuso=//p' "$CONF" 2>/dev/null | head -1 | tr -d '[:space:]')
[ -n "$FUSO" ] || exit 0
# validacao dura: o nome precisa ser um caminho RELATIVO simples
# dentro da arvore de fusos e o arquivo precisa existir - nada
# de "..", nada de caminho absoluto (o valor vem de um arquivo
# do disco de dados, mas a regra da casa e nao confiar).
case "$FUSO" in
  *..*|/*|*" "*) echo "hora: fuso invalido no hora.conf: '$FUSO'" >&2; exit 1 ;;
esac
if [ -f "$ZONAS/$FUSO" ]; then
  ln -sf "$ZONAS/$FUSO" /etc/localtime
  printf '%s\n' "$FUSO" > /etc/timezone 2>/dev/null
  echo "hora: fuso aplicado: $FUSO"
else
  echo "hora: fuso '$FUSO' nao existe em $ZONAS - mantido o atual" >&2
  exit 1
fi
