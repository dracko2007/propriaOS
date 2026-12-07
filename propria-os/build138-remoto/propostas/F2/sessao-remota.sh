#!/bin/sh
# Propria OS Server (Etapa 8): sessao remota Propria UX.
#
# (Cabecalho original preservado no componente: quem chama e o
# xrdp-sesman via /etc/xrdp/startwm.sh; roda COMO O USUARIO
# LOGADO; HOME = dados/usuarios/<nome>; MOZ_DISABLE_CONTENT_
# SANDBOX=1 pelo contorno provado na build120.)
#
# build138 (F2): o laco do desktop ganha SAIDA. Antes era
# `while true` sem condicao: um "Sair" da sessao nao tinha como
# encerrar a sessao - o energia.sh matava icewm/pcmanfm (Xorg/X
# nem existem no Xvnc), o desktop seguia vivo sem WM, e se ele
# morresse o laco o relancava em 2 s. Agora o laco confere a
# marca de fim DESTA sessao (/tmp/propria-sessao-fim-<uid>,
# gravada pelo ramo "sair" do energia.sh) antes de cada
# relancamento: com a marca presente, o script encerra o
# startwm, o sesman derruba o Xvnc e o usuario volta a tela de
# login do xrdp. A marca e removida na SUBIDA (marca velha de
# uma sessao anterior nao pode encurtar esta).
USUARIO=$(whoami)
BASE=/opt/propria/dados/usuarios/$USUARIO
if [ -d "$BASE" ]; then
  HOME=$BASE
  export HOME
fi
export XDG_RUNTIME_DIR=/tmp/runtime-$USUARIO
mkdir -p "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR"
mkdir -p "$HOME/Desktop" "$HOME/.config" 2>/dev/null
for f in "$HOME"/*; do
  [ -f "$f" ] || continue
  ln -sf "$f" "$HOME/Desktop/" 2>/dev/null
done
setxkbmap jp 2>/dev/null
export MOZ_DISABLE_CONTENT_SANDBOX=1
eval $(dbus-launch --sh-syntax) 2>/dev/null
cd /opt/propria || exit 1
LOG=$HOME/desktop-remoto.log
echo "sessao remota Propria UX de $USUARIO em $DISPLAY ($(date))" >> "$LOG" 2>/dev/null
MARCA_FIM="/tmp/propria-sessao-fim-$(id -u)"
rm -f "$MARCA_FIM" 2>/dev/null
pcmanfm --desktop >/dev/null 2>&1 &
icewm >/dev/null 2>&1 &
# Janela do gestor de arquivos ja aberta na pasta do usuario.
pcmanfm "$HOME" >/dev/null 2>&1 &
# O laco do console, com a saida da build138: se o desktop em
# Propria encerrar, volta - A MENOS que a sessao esteja
# encerrando de proposito (o "Sair").
while [ ! -f "$MARCA_FIM" ]; do
  ./propria-c apps/desktop_sessao.propria >> "$LOG" 2>&1
  [ -f "$MARCA_FIM" ] && break
  echo "desktop Propria (remoto) encerrado - reiniciando em 2s" >> "$LOG" 2>/dev/null
  sleep 2
done
echo "sessao remota de $USUARIO encerrada pelo Sair ($(date))" >> "$LOG" 2>/dev/null
# Derruba o que restou DESTA sessao (processos do proprio uid) e
# devolve o controle ao sesman, que fecha o Xvnc.
killall icewm 2>/dev/null
killall pcmanfm 2>/dev/null
exit 0
