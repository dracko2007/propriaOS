#!/bin/bash
cd "$(dirname "$0")"
MOTOR=$PWD/propria-c-teste
export DISPLAY=:99
foto() { ffmpeg -y -loglevel error -f x11grab -video_size 1366x768 -i :99 -frames:v 1 "$1"; }
mata() { pkill -f propria-c-teste 2>/dev/null; sleep 1; }
for v in antes depois; do
  cd $PWD/amb-$v
  export HOME=$PWD
  $MOTOR apps/desktop_sessao.propria > ../log-$v-sessao.txt 2>&1 &
  sleep 8; foto ../$v-sessao-barra.png
  ./../clique 1305 746
  sleep 2; foto ../$v-sessao-datahora.png
  mata
  cd ..
done
echo SESSAO-FIM
head -3 log-antes-sessao.txt log-depois-sessao.txt
