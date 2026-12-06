#!/bin/bash
# Verificacao local caixa_arredondada (build133): motor 9.15 + Xvfb.
cd "$(dirname "$0")"
MOTOR=$PWD/propria-c-teste
export DISPLAY=:99

foto() { ffmpeg -y -loglevel error -f x11grab -video_size 1366x768 -i :99 -frames:v 1 "$1"; }
mata() { pkill -f propria-c-teste 2>/dev/null; sleep 1; }

# Xvfb :99 ja esta rodando (1366x768x24)

for v in antes depois; do
  cd $PWD/amb-$v
  export HOME=$PWD
  $MOTOR apps/calculadora.propria > ../log-$v-calc.txt 2>&1 &
  sleep 3; foto ../$v-calculadora.png; mata
  $MOTOR apps/bloco_de_notas.propria > ../log-$v-bloco.txt 2>&1 &
  sleep 3; foto ../$v-bloco.png; mata
  cd ..
done

# Painel de Controle Luna (apps 9.3.32) - regressao da 9.3.31
cd $PWD/amb-depois
export HOME=$PWD
$MOTOR apps/configuracoes.propria > ../log-depois-config.txt 2>&1 &
sleep 3; foto ../depois-config-painel-luna.png; mata
cd ..

# Sessao desktop Luna: barra (slots) + popup Data e Hora
for v in antes depois; do
  cd $PWD/amb-$v
  export HOME=$PWD
  $MOTOR apps/desktop_sessao.propria > ../log-$v-sessao.txt 2>&1 &
  sleep 7; foto ../$v-sessao-barra.png
  ./../clique 1305 746
  sleep 2; foto ../$v-sessao-datahora.png
  mata
  cd ..
done
echo TESTES-FIM
ls -la *.png
