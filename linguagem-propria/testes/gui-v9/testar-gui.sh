#!/bin/bash
# Teste de ponta a ponta da GUI v9.0 (motor C + Xvfb + xdotool).
# Sobe o apps/painel_gui.propria numa tela virtual, clica nos botoes
# de verdade e confere: (1) o marcador que o retorno de chamada grava,
# (2) a saida do programa, (3) o encerramento pelo botao Fechar.
# Uso: ./testar-gui.sh [caminho-do-motor]   (padrao: motor-c/propria-c)
set -u
cd "$(dirname "$0")"
RAIZ=$(cd ../.. && pwd)
MOTOR=${1:-$RAIZ/motor-c/propria-c}
export ASAN_OPTIONS=${ASAN_OPTIONS:-detect_leaks=0}
rm -f marcador-gui.txt saida.txt tela.png
Xvfb :99 -screen 0 1024x768x24 >/dev/null 2>&1 &
XVFB_PID=$!
export DISPLAY=:99
sleep 1
"$MOTOR" "$RAIZ/apps/painel_gui.propria" > saida.txt 2>&1 &
APP_PID=$!
WID=""
for i in $(seq 1 50); do
    WID=$(xdotool search --name "Meu NAS" 2>/dev/null | head -1)
    [ -n "$WID" ] && break
    sleep 0.2
done
if [ -z "$WID" ]; then
    echo "FALHOU: a janela 'Meu NAS' nao apareceu"
    cat saida.txt
    kill $APP_PID $XVFB_PID 2>/dev/null
    exit 1
fi
eval $(xdotool getwindowgeometry --shell "$WID")
echo "janela encontrada: id=$WID pos=${X},${Y} tamanho=${WIDTH}x${HEIGHT}"
import -window root tela.png 2>/dev/null && echo "captura salva: tela.png"
# Botao "Ligar torrent" fica em (24, 80) na janela, altura 30:
# clica em (64, 95) relativo a janela - dentro do botao com folga.
xdotool mousemove $((X + 64)) $((Y + 95)) click 1
sleep 1
if [ -f marcador-gui.txt ]; then
    echo "OK: retorno de chamada disparou, marcador: $(cat marcador-gui.txt)"
else
    echo "FALHOU: o clique nao disparou o retorno de chamada (sem marcador)"
fi
# Botao "Fechar" fica em (24, 130): clica em (64, 145) relativo.
xdotool mousemove $((X + 64)) $((Y + 145)) click 1
sleep 1
if kill -0 $APP_PID 2>/dev/null; then
    echo "FALHOU: o programa nao encerrou pelo botao Fechar"
    kill $APP_PID 2>/dev/null
    ENC=0
else
    echo "OK: o programa encerrou pelo botao Fechar"
    ENC=1
fi
wait $APP_PID 2>/dev/null; RC=$?
echo "--- saida do programa (exit=$RC) ---"
cat saida.txt
kill $XVFB_PID 2>/dev/null
if [ -f marcador-gui.txt ] && [ "$ENC" = 1 ] && [ $RC -eq 0 ] \
        && grep -q "clique: ligar torrent" saida.txt \
        && grep -q "painel encerrado" saida.txt; then
    echo "RESULTADO: PASSOU"
else
    echo "RESULTADO: FALHOU"
    exit 1
fi
