#!/bin/bash
# Teste de ponta a ponta da GUI v9.2 (passo 3: prototipo do desktop
# em Propria) com motor C + Xvfb + xdotool.
# Sobe o apps/desktop_gui.propria numa tela virtual de 1280x800 com
# PROPRIA_DESKTOP_TESTE=1 (nada e executado; lancamentos viram
# marcadores) e confere:
# (1) a barra aparece no rodape (posicao() da v9.2: y=760) - captura
#     em tela3.png;
# (2) o relogio anda: marcador-relogio.txt muda em ~2s;
# (3) clicar em Iniciar abre o menu (janela em y=636) - captura em
#     tela3-menu.png;
# (4) clicar em "Terminal" na lista grava "Terminal" em
#     marcador-desktop.txt e fecha o menu;
# (5) o botao Encerrar da area de trabalho encerra com saida limpa.
# Uso: ./testar-gui3.sh [caminho-do-motor]  (padrao: motor-c/propria-c)
set -u
cd "$(dirname "$0")"
RAIZ=$(cd ../.. && pwd)
MOTOR=${1:-$RAIZ/motor-c/propria-c}
export ASAN_OPTIONS=${ASAN_OPTIONS:-detect_leaks=0}
rm -f marcador-desktop.txt marcador-relogio.txt saida3.txt tela3.png tela3-menu.png
Xvfb :99 -screen 0 1280x800x24 >/dev/null 2>&1 &
XVFB_PID=$!
export DISPLAY=:99
sleep 1
PROPRIA_DESKTOP_TESTE=1 "$MOTOR" "$RAIZ/apps/desktop_gui.propria" > saida3.txt 2>&1 &
APP_PID=$!
falhar() {
    echo "FALHOU: $1"
    cat saida3.txt
    kill $APP_PID $XVFB_PID 2>/dev/null
    exit 1
}
BARRA=""
for i in $(seq 1 50); do
    BARRA=$(xdotool search --name "Barra Propria" 2>/dev/null | head -1)
    [ -n "$BARRA" ] && break
    sleep 0.2
done
[ -n "$BARRA" ] || falhar "a janela 'Barra Propria' nao apareceu"
eval $(xdotool getwindowgeometry --shell "$BARRA")
echo "barra encontrada: id=$BARRA pos=${X},${Y} tamanho=${WIDTH}x${HEIGHT}"
BARRA_OK=0
if [ "$Y" = 760 ] && [ "$WIDTH" = 1280 ] && [ "$HEIGHT" = 40 ]; then
    echo "OK: posicao() deixou a barra no rodape (0, 760) com 1280x40"
    BARRA_OK=1
else
    echo "FALHOU: barra fora do lugar esperado (y=760, 1280x40)"
fi
import -window root tela3.png 2>/dev/null && echo "captura salva: tela3.png"
# Relogio: o marcador de 1s precisa mudar entre duas leituras.
for i in $(seq 1 40); do [ -s marcador-relogio.txt ] && break; sleep 0.25; done
R1=$(cat marcador-relogio.txt 2>/dev/null)
sleep 2.2
R2=$(cat marcador-relogio.txt 2>/dev/null)
RELOGIO=0
if [ -n "$R1" ] && [ -n "$R2" ] && [ "$R1" != "$R2" ]; then
    echo "OK: relogio avancou de '$R1' para '$R2'"
    RELOGIO=1
else
    echo "FALHOU: relogio nao avancou ('$R1' -> '$R2')"
fi
# Iniciar: botao em (8, 5) de 80x30 na barra - centro (48, 20).
eval $(xdotool getwindowgeometry --shell "$BARRA")
xdotool mousemove $((X + 48)) $((Y + 20)) click 1
MENU=""
for i in $(seq 1 50); do
    MENU=$(xdotool search --name "Menu Iniciar" 2>/dev/null | head -1)
    [ -n "$MENU" ] && break
    sleep 0.2
done
[ -n "$MENU" ] || falhar "o menu Iniciar nao abriu"
sleep 0.5   # a janela nasce em (0,0) e a posicao() a move; espera assentar
eval $(xdotool getwindowgeometry --shell "$MENU")
echo "menu encontrado: id=$MENU pos=${X},${Y} tamanho=${WIDTH}x${HEIGHT}"
MENU_OK=0
if [ "$Y" = 636 ]; then
    echo "OK: menu aberto logo acima da barra (y=636)"
    MENU_OK=1
else
    echo "FALHOU: menu fora do lugar esperado (y=636)"
fi
import -window root tela3-menu.png 2>/dev/null && echo "captura salva: tela3-menu.png"
# Lista em (4, 4): a primeira linha ("Terminal") tem centro ~ (104, 13).
xdotool mousemove $((X + 104)) $((Y + 13)) click 1
sleep 0.6
ITEM=0
if [ -f marcador-desktop.txt ] && [ "$(cat marcador-desktop.txt)" = "Terminal" ]; then
    echo "OK: item Terminal selecionado lancou pelo marcador de teste"
    ITEM=1
else
    echo "FALHOU: marcador do lancamento: $(cat marcador-desktop.txt 2>/dev/null)"
fi
MENU_FECHOU=0
if [ -z "$(xdotool search --name 'Menu Iniciar' 2>/dev/null)" ]; then
    echo "OK: o menu fechou apos a escolha"
    MENU_FECHOU=1
else
    echo "FALHOU: o menu continuou aberto apos a escolha"
fi
# Encerrar: botao em (24, 700) de 80x30 na area - centro (64, 715).
AREA=$(xdotool search --name "Desktop Propria" 2>/dev/null | head -1)
[ -n "$AREA" ] || falhar "a janela 'Desktop Propria' sumiu"
eval $(xdotool getwindowgeometry --shell "$AREA")
xdotool mousemove $((X + 64)) $((Y + 715)) click 1
sleep 1
ENC=0
if kill -0 $APP_PID 2>/dev/null; then
    echo "FALHOU: o programa nao encerrou pelo botao Encerrar"
    kill $APP_PID 2>/dev/null
else
    echo "OK: o programa encerrou pelo botao Encerrar"
    ENC=1
fi
wait $APP_PID 2>/dev/null; RC=$?
echo "--- saida do programa (exit=$RC) ---"
cat saida3.txt
kill $XVFB_PID 2>/dev/null
if [ "$BARRA_OK" = 1 ] && [ "$RELOGIO" = 1 ] && [ "$MENU_OK" = 1 ] \
        && [ "$ITEM" = 1 ] && [ "$MENU_FECHOU" = 1 ] && [ "$ENC" = 1 ] \
        && [ $RC -eq 0 ] && grep -q "teste: lancaria Terminal" saida3.txt \
        && grep -q "desktop encerrado" saida3.txt; then
    echo "RESULTADO: PASSOU"
else
    echo "RESULTADO: FALHOU"
    exit 1
fi
