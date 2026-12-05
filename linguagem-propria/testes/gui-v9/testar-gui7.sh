#!/bin/bash
# Teste de ponta a ponta da GUI v9.12 (build125): remontar a
# tela a cada tique NAO pode esgotar os temporizadores.
# Sobe o remontar_gui.propria numa tela virtual e espera o
# marcador chegar a volta 40 com fim=ok, sem o erro
# "limite de temporizadores" na saida.
# Uso: ./testar-gui7.sh [caminho-do-motor]  (padrao: motor-c/propria-c)
set -u
cd "$(dirname "$0")"
RAIZ=$(cd ../.. && pwd)
MOTOR=${1:-$RAIZ/motor-c/propria-c}
export ASAN_OPTIONS=${ASAN_OPTIONS:-detect_leaks=0}
rm -f marcador-remontar.txt saida7.txt
Xvfb :99 -screen 0 1024x768x24 >/dev/null 2>&1 &
XVFB_PID=$!
export DISPLAY=:99
sleep 1
"$MOTOR" "$RAIZ/testes/gui-v9/remontar_gui.propria" > saida7.txt 2>&1 &
APP_PID=$!
OK=0
for i in $(seq 1 60); do
    if grep -q "fim=ok" marcador-remontar.txt 2>/dev/null; then
        OK=1
        break
    fi
    if ! kill -0 $APP_PID 2>/dev/null; then
        break
    fi
    sleep 0.5
done
sleep 0.5
FALHAS=0
if [ "$OK" = "1" ]; then
    echo "OK: 40 remontagens com temporizador e janela, sem esgotar as vagas"
else
    echo "FALHOU: o marcador nao chegou a fim=ok:"
    cat marcador-remontar.txt 2>/dev/null
    FALHAS=1
fi
if grep -q "limite de temporizadores" saida7.txt; then
    echo "FALHOU: erro de limite de temporizadores na saida"
    FALHAS=1
fi
if grep -q "limite de janelas" saida7.txt; then
    echo "FALHOU: erro de limite de janelas na saida"
    FALHAS=1
fi
if kill -0 $APP_PID 2>/dev/null; then
    echo "FALHOU: o app nao encerrou sozinho"
    kill $APP_PID 2>/dev/null
    FALHAS=1
else
    echo "OK: app encerrou sozinho"
fi
kill $XVFB_PID 2>/dev/null
if [ "$FALHAS" = "0" ]; then
    echo "testar-gui7: PASSOU"
else
    echo "testar-gui7: FALHOU"
    cat saida7.txt
    exit 1
fi
