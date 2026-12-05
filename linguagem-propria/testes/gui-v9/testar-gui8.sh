#!/bin/bash
# Teste de ponta a ponta da GUI v9.14 (build129, porte Luna):
# monta gradiente/caixa/caixa_arredondada/rotulo_cor/botao_cor/
# area_clique com cor_hover JUNTO de cartao/barra_progresso
# (v9.8) e lista+selecionar_lista (v9.13) e espera o app
# encerrar sozinho com o marcador luna=ok, sem erros na saida.
# Uso: ./testar-gui8.sh [caminho-do-motor]  (padrao: motor-c/propria-c)
set -u
cd "$(dirname "$0")"
RAIZ=$(cd ../.. && pwd)
MOTOR=${1:-$RAIZ/motor-c/propria-c}
rm -f marcador-luna.txt saida8.txt
Xvfb :98 -screen 0 1024x768x24 >/dev/null 2>&1 &
XVFB_PID=$!
export DISPLAY=:98
sleep 1
"$MOTOR" "$RAIZ/testes/gui-v9/luna_gui.propria" > saida8.txt 2>&1 &
APP_PID=$!
OK=0
for i in $(seq 1 40); do
    if grep -q "luna=ok" marcador-luna.txt 2>/dev/null; then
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
    echo "OK: janela Luna montou inteira e o temporizador fechou"
else
    echo "FALHOU: o marcador nao chegou a luna=ok:"
    cat marcador-luna.txt 2>/dev/null
    FALHAS=1
fi
if grep -qE "espera [0-9]+ argumentos|funcao nao definida|limite de" saida8.txt; then
    echo "FALHOU: erro de montagem na saida"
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
    echo "testar-gui8: PASSOU"
else
    echo "testar-gui8: FALHOU"
    cat saida8.txt
    exit 1
fi
