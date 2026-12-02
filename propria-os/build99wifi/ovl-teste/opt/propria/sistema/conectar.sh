#!/bin/sh
# Propria OS Terminal: lanca o xfreerdp em tela cheia e espera.
# Uso: conectar.sh <servidor> <usuario>
# A senha chega em /opt/propria/terminal-pass.tmp (0600, na RAM),
# gravada pela app de login; este script le e APAGA o arquivo antes
# de conectar. A senha NAO vai para disco nem para o terminal.conf.
# Imprime "RDPFIM:<codigo>" no stdout ao encerrar (a app le isso).
SERV="$1"
USU="$2"
ARQ=/opt/propria/terminal-pass.tmp
PASS=""
if [ -f "$ARQ" ]; then
  PASS=$(cat "$ARQ")
  rm -f "$ARQ"
fi
if [ -z "$SERV" ] || [ -z "$USU" ] || [ -z "$PASS" ]; then
  echo "RDPFIM:2"
  exit 0
fi
# A sessao X do Terminal nasce do OpenRC (90-desktop.start -> xinit)
# e NAO tem HOME no ambiente. Sem HOME o FreeRDP 2.11.7 morre na
# hora com codigo 1 e log vazio (provado no aceite da Etapa 9:
# mesmo cliente, mesmo servidor - com HOME=/root conecta, sem
# HOME sai em silencio). A sessao roda como root: garante a base.
if [ -z "$HOME" ]; then
  HOME=/root
  export HOME
fi
# FreeRDP 2.11.7 (Alpine 3.21): /f tela cheia, /cert-ignore aceita o
# certificado autoassinado do xrdp do Server, /dynamic-resolution
# acompanha o tamanho da janela, /network:lan da uma sessao fluida
# na LAN. /bpp:24 e OBRIGATORIO: sem ele o cliente pede 32bpp e o
# sesman do xrdp lanca o Xvnc com -depth 32, que o TigerVNC recusa
# ("X server could not be started") - provado no aceite da Etapa 9.
# A senha vai em /p: (argv) - exposicao conhecida do quiosque
# mono-usuario, documentada nas NOTAS.
xfreerdp /v:"$SERV" /u:"$USU" /p:"$PASS" /f /cert-ignore /bpp:24 \
  /dynamic-resolution /network:lan >/tmp/rdp.log 2>&1
COD=$?
PASS=""
echo "RDPFIM:$COD"
exit 0
