#!/bin/bash
# Teste de ponta a ponta da GUI v9.1 (passo 2: campo, lista,
# mudar_texto, temporizador) com motor C + Xvfb + xdotool.
# Sobe o apps/formulario_gui.propria numa tela virtual e:
# (1) clica no campo e digita "manga" de verdade,
# (2) clica em Adicionar e confere o item na lista pelo retorno de
#     chamada de selecao (marcador-gui2.txt com o texto digitado),
# (3) espera o temporizador de 1s avancar o contador (marcador-tempo),
# (4) captura a tela em tela2.png e encerra pelo botao Fechar.
# Uso: ./testar-gui2.sh [caminho-do-motor]  (padrao: motor-c/propria-c)
set -u
cd "$(dirname "$0")"
RAIZ=$(cd ../.. && pwd)
MOTOR=${1:-$RAIZ/motor-c/propria-c}
export ASAN_OPTIONS=${ASAN_OPTIONS:-detect_leaks=0}
rm -f marcador-gui2.txt marcador-tempo.txt saida2.txt tela2.png
Xvfb :99 -screen 0 1024x768x24 >/dev/null 2>&1 &
XVFB_PID=$!
export DISPLAY=:99
sleep 1
"$MOTOR" "$RAIZ/apps/formulario_gui.propria" > saida2.txt 2>&1 &
APP_PID=$!
WID=""
for i in $(seq 1 50); do
    WID=$(xdotool search --name "Formulario" 2>/dev/null | head -1)
    [ -n "$WID" ] && break
    sleep 0.2
done
if [ -z "$WID" ]; then
    echo "FALHOU: a janela 'Formulario' nao apareceu"
    cat saida2.txt
    kill $APP_PID $XVFB_PID 2>/dev/null
    exit 1
fi
eval $(xdotool getwindowgeometry --shell "$WID")
echo "janela encontrada: id=$WID pos=${X},${Y} tamanho=${WIDTH}x${HEIGHT}"
# Campo de texto em (24, 42) com 300x28: clica no centro (174, 56).
xdotool mousemove $((X + 174)) $((Y + 56)) click 1
sleep 0.4
xdotool type --delay 60 "manga"
sleep 0.4
# Botao "Adicionar" em (336, 41): clica no centro aprox. (377, 56).
xdotool mousemove $((X + 377)) $((Y + 56)) click 1
sleep 0.6
# Lista em (24, 108): a primeira linha ocupa ~19px; clica em (124, 117).
xdotool mousemove $((X + 124)) $((Y + 117)) click 1
sleep 0.6
SEL=0
if [ -f marcador-gui2.txt ] && [ "$(cat marcador-gui2.txt)" = "manga" ]; then
    echo "OK: item digitado foi para a lista e a selecao disparou com o texto"
    SEL=1
else
    echo "FALHOU: marcador de selecao ausente ou diferente: $(cat marcador-gui2.txt 2>/dev/null)"
fi
# Temporizador de 1s: o contador precisa chegar a 2 ou mais.
TEMPO=0
for i in $(seq 1 40); do
    if [ -f marcador-tempo.txt ] && [ "$(cat marcador-tempo.txt)" -ge 2 ] 2>/dev/null; then
        TEMPO=1
        break
    fi
    sleep 0.25
done
if [ "$TEMPO" = 1 ]; then
    echo "OK: temporizador avancou o contador ate $(cat marcador-tempo.txt)"
else
    echo "FALHOU: temporizador nao avancou (marcador-tempo: $(cat marcador-tempo.txt 2>/dev/null))"
fi
import -window root tela2.png 2>/dev/null && echo "captura salva: tela2.png"
# Botao "Fechar" em (24, 280): clica no centro (64, 295).
xdotool mousemove $((X + 64)) $((Y + 295)) click 1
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
cat saida2.txt
kill $XVFB_PID 2>/dev/null
if [ "$SEL" = 1 ] && [ "$TEMPO" = 1 ] && [ "$ENC" = 1 ] && [ $RC -eq 0 ] \
        && grep -q "adicionado: manga" saida2.txt \
        && grep -q "escolhido: manga" saida2.txt \
        && grep -q "formulario encerrado" saida2.txt; then
    echo "RESULTADO: PASSOU"
else
    echo "RESULTADO: FALHOU"
    exit 1
fi
