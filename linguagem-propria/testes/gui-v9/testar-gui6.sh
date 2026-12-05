#!/bin/bash
# Teste de ponta a ponta da GUI v9.10 (build125): a area_clique
# entrega PRESSIONAR/ARRASTAR/SOLTAR com coordenadas
# (clique_tipo/clique_x/clique_y) e medir_texto() mede a fonte
# de verdade. Sobe o arrasto_gui.propria numa tela virtual e:
# (1) confere o marcador-medida (WWWW > iiii, vazio = 0),
# (2) aperta na area em (76, 40), arrasta em passos ate
#     (176, 90) e solta - o marcador precisa ter t=1 no ponto
#     inicial, ao menos um t=2 no caminho e t=3 no ponto final,
# (3) roda a rodinha (botao 5) sobre a area: t=1 com b=5,
# (4) encerra pelo botao Fechar.
# Uso: ./testar-gui6.sh [caminho-do-motor]  (padrao: motor-c/propria-c)
set -u
cd "$(dirname "$0")"
RAIZ=$(cd ../.. && pwd)
MOTOR=${1:-$RAIZ/motor-c/propria-c}
export ASAN_OPTIONS=${ASAN_OPTIONS:-detect_leaks=0}
rm -f marcador-arrasto.txt marcador-medida.txt saida6.txt tela6.png
Xvfb :99 -screen 0 1024x768x24 >/dev/null 2>&1 &
XVFB_PID=$!
export DISPLAY=:99
sleep 1
"$MOTOR" "$RAIZ/testes/gui-v9/arrasto_gui.propria" > saida6.txt 2>&1 &
APP_PID=$!
WID=""
for i in $(seq 1 50); do
    WID=$(xdotool search --name "Arrasto" 2>/dev/null | head -1)
    [ -n "$WID" ] && break
    sleep 0.2
done
if [ -z "$WID" ]; then
    echo "FALHOU: a janela 'Arrasto' nao apareceu"
    cat saida6.txt
    kill $APP_PID $XVFB_PID 2>/dev/null
    exit 1
fi
eval $(xdotool getwindowgeometry --shell "$WID")
echo "janela encontrada: id=$WID pos=${X},${Y} tamanho=${WIDTH}x${HEIGHT}"
FALHAS=0
# (1) medir_texto
sleep 0.5
MED=$(cat marcador-medida.txt 2>/dev/null)
set -- $MED
if [ -n "${1:-}" ] && [ -n "${2:-}" ] && [ "${2}" -gt "${1}" ] && [ "${1}" -gt 0 ] && [ "${3:-x}" = "0" ]; then
    echo "OK: medir_texto (iiii=$1, WWWW=$2, vazio=0)"
else
    echo "FALHOU: marcador-medida inesperado: '$MED'"
    FALHAS=1
fi
# (2) arrasto: a area fica em (24, 80) da janela; o ponto
# inicial (76, 40) da area = (100, 120) da janela; o final
# (176, 90) da area = (200, 170) da janela.
xdotool mousemove $((X + 100)) $((Y + 120)) mousedown 1
sleep 0.3
xdotool mousemove $((X + 130)) $((Y + 135))
sleep 0.2
xdotool mousemove $((X + 165)) $((Y + 152))
sleep 0.2
xdotool mousemove $((X + 200)) $((Y + 170))
sleep 0.3
xdotool mouseup 1
sleep 0.6
import -window "$WID" tela6.png 2>/dev/null || xdotool windowactivate "$WID" && import -window root tela6.png 2>/dev/null
M=$(cat marcador-arrasto.txt 2>/dev/null)
echo "--- marcador-arrasto ---"
echo "$M"
echo "------------------------"
if echo "$M" | grep -q "t=1 b=1 x=7[0-9] y=[34][0-9]"; then
    echo "OK: pressionar registrado no ponto inicial"
else
    echo "FALHOU: sem t=1 no ponto inicial"; FALHAS=1
fi
if echo "$M" | grep -q "t=2 b=1"; then
    echo "OK: arrastar registrado no caminho"
else
    echo "FALHOU: sem t=2 no caminho"; FALHAS=1
fi
if echo "$M" | grep -q "t=3 b=1 x=17[0-9] y=[89][0-9]"; then
    echo "OK: soltar registrado no ponto final"
else
    echo "FALHOU: sem t=3 no ponto final"; FALHAS=1
fi
# (3) rodinha sobre a area (botao 5 = para baixo)
xdotool mousemove $((X + 120)) $((Y + 130)) click 5
sleep 0.5
if grep -q "t=1 b=5" marcador-arrasto.txt 2>/dev/null; then
    echo "OK: rodinha (b=5) entregue a area"
else
    echo "FALHOU: rodinha nao chegou a area"; FALHAS=1
fi
# (4) Fechar pelo botao (em 24, 256; centro ~ (64, 271))
xdotool mousemove $((X + 64)) $((Y + 271)) click 1
sleep 0.8
if kill -0 $APP_PID 2>/dev/null; then
    echo "FALHOU: o app nao encerrou pelo botao Fechar"
    kill $APP_PID 2>/dev/null
    FALHAS=1
else
    echo "OK: app encerrado pelo botao Fechar"
fi
kill $XVFB_PID 2>/dev/null
if [ "$FALHAS" = "0" ]; then
    echo "testar-gui6: PASSOU"
else
    echo "testar-gui6: FALHOU"
    exit 1
fi
