#!/bin/sh
# build139 (desktop 9.4.29): no modo Luna, a casca é SÓ a barra
# Luna — este script IMPÕE o estado da casca do IceWM.
#
# O relato do dono (2026-12-08, foto do hardware real): no Luna
# a barra Propria aparecia como JANELA COMUM (moldura e título do
# IceWM) e a barra do IceWM continuava visível embaixo — DUAS
# barras. Pela fonte publicada isso não podia acontecer: o
# preferences do componente traz ShowTaskBar=0 e o winoptions
# traz a classe PropriaBarra como dock sem moldura, e nenhum
# caminho do Luna toca essas chaves. Ou seja: na máquina dele o
# IceWM subiu com OUTRO estado (arquivo local divergente do
# componente, config de usuário sombreando, WM antigo em
# memória) — e nada no sistema conferia nem reparava isso.
#
# Correção: quem escolhe o Luna ganha a imposição. Este script
# é chamado SÓ no ramo Luna (xinitrc no boot frio, antes do
# icewm subir; interface-aplicar.sh na troca em sessão) e:
#   1. reescreve no /etc/icewm/preferences as chaves da casca
#      (acrescenta a linha se a chave sumiu):
#        ShowTaskBar=0, TaskBarShowWorkspaces=0,
#        TaskBarShowWindowListMenu=0, TaskBarAtBottom=1;
#   2. confere o /etc/icewm/winoptions: se as regras da classe
#      PropriaBarra faltarem, acrescenta o bloco canônico (o
#      mesmo que o componente distribui);
#   3. imprime MUDOU se alterou alguma coisa (o chamador usa
#      para reiniciar o icewm em sessão) ou OK se já estava
#      tudo no lugar — e anota o desfecho no log da sessão.
#
# O que ele NÃO faz: o IceWM continua existindo como
# GERENCIADOR DE JANELAS (mover, redimensionar, molduras dos
# apps) — o que some é só a casca dele (a barra dele), que no
# Luna é a barra Propria, como no Propria UX desde sempre.
# No modo Propria UX este script nunca é chamado: o UX fica
# intocado.
PREFS=/etc/icewm/preferences
WINOPT=/etc/icewm/winoptions
LOG=/var/log/desktop.log
MUDOU=0

anota() {
  echo "Propria UX: casca Luna - $1" >> "$LOG" 2>/dev/null
}

# poe_chave CHAVE VALOR: garante "CHAVE=VALOR" no preferences
# (troca a linha se existe com outro valor; acrescenta se não
# existe). Marca MUDOU quando mexe.
poe_chave() {
  if grep -q "^$1=" "$PREFS" 2>/dev/null; then
    if ! grep -q "^$1=$2\$" "$PREFS" 2>/dev/null; then
      sed -i "s|^$1=.*|$1=$2|" "$PREFS" 2>/dev/null && MUDOU=1
      anota "preferences: $1 forçado para $2 (estava divergente)"
    fi
  else
    echo "$1=$2" >> "$PREFS" 2>/dev/null && MUDOU=1
    anota "preferences: $1 não existia; gravado $2"
  fi
}

if [ -f "$PREFS" ]; then
  poe_chave ShowTaskBar 0
  poe_chave TaskBarShowWorkspaces 0
  poe_chave TaskBarShowWindowListMenu 0
  poe_chave TaskBarAtBottom 1
else
  anota "AVISO: $PREFS não existe; casca não imposta"
fi

# O bloco canônico da barra: é o que o componente distribui no
# winoptions. Se a regra sumiu do arquivo da máquina, ela volta.
if [ -f "$WINOPT" ]; then
  if ! grep -q '^PropriaBarra\.dTitleBar' "$WINOPT" 2>/dev/null; then
    cat >> "$WINOPT" 2>/dev/null <<'EOF'

# build139: bloco da barra restaurado pela imposição da casca
# Luna (icewm-casca.sh) - as regras da classe PropriaBarra
# faltavam neste arquivo.
PropriaBarra.dTitleBar: 0
PropriaBarra.dBorder: 0
PropriaBarra.allWorkspaces: 1
propria-barra.PropriaBarra.dTitleBar: 0
propria-barra.PropriaBarra.dBorder: 0
propria-barra.PropriaBarra.allWorkspaces: 1
propria-barra.PropriaBarra.layer: Dock
EOF
    if grep -q '^PropriaBarra\.dTitleBar' "$WINOPT" 2>/dev/null; then
      MUDOU=1
      anota "winoptions: regras PropriaBarra restauradas"
    else
      anota "AVISO: não consegui escrever em $WINOPT"
    fi
  fi
else
  anota "AVISO: $WINOPT não existe; regras da barra não conferidas"
fi

if [ "$MUDOU" = 1 ]; then
  echo MUDOU
else
  echo OK
fi
exit 0
