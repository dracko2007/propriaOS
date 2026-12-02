#!/bin/bash
# Teste de ponta a ponta da GUI v9.4: tela() nas resolucoes
# 1280x800 e 1920x1080 (Xvfb), tema(), painel() e texto Xft.
# Uso: ./testar-gui5.sh [caminho-do-motor]
set -u
cd "$(dirname "$0")"
RAIZ=$(cd ../.. && pwd)
MOTOR=${1:-$RAIZ/motor-c/propria-c}
export ASAN_OPTIONS=${ASAN_OPTIONS:-detect_leaks=0}
FALHAS=0
for RES in 1280x800 1920x1080; do
    rm -f marcador-tela.txt saida5.txt "tela5-$RES.png"
    Xvfb :98 -screen 0 "${RES}x24" >/dev/null 2>&1 &
    XVFB_PID=$!
    export DISPLAY=:98
    sleep 1
    "$MOTOR" ux_gui.propria > saida5.txt 2>&1 &
    APP_PID=$!
    WID=""
    for i in $(seq 1 50); do
        WID=$(xdotool search --name "Teste UX" 2>/dev/null | head -1)
        [ -n "$WID" ] && break
        sleep 0.2
    done
    if [ -z "$WID" ]; then echo "FALHOU ($RES): janela nao apareceu"; cat saida5.txt; FALHAS=1
    else
        sleep 1
        import -window root "tela5-$RES.png" 2>/dev/null && echo "captura salva: tela5-$RES.png"
        eval $(xdotool getwindowgeometry --shell "$WID")
        echo "janela em ${X},${Y} (${WIDTH}x${HEIGHT}) na tela $RES"
        xdotool mousemove $((X + 60)) $((Y + 375)) click 1
        sleep 1
        if kill -0 $APP_PID 2>/dev/null; then echo "FALHOU ($RES): nao encerrou"; kill $APP_PID 2>/dev/null; FALHAS=1; fi
    fi
    wait $APP_PID 2>/dev/null
    if [ "$(cat marcador-tela.txt 2>/dev/null)" = "$RES" ]; then echo "OK ($RES): tela() = $RES"; else echo "FALHOU ($RES): marcador=$(cat marcador-tela.txt 2>/dev/null)"; FALHAS=1; fi
    grep -q "teste ux encerrado" saida5.txt || { echo "FALHOU ($RES): saida"; cat saida5.txt; FALHAS=1; }
    kill $XVFB_PID 2>/dev/null
    unset DISPLAY
done
if [ "$FALHAS" = 0 ]; then echo "RESULTADO: PASSOU"; else echo "RESULTADO: FALHOU"; exit 1; fi
