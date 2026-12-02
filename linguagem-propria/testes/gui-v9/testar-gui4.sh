#!/bin/bash
# Teste de ponta a ponta da GUI v9.3 (primitiva imagem()).
# Gera um PNG e um JPEG conhecidos (PIL), sobe o imagem_gui.propria
# no Xvfb, captura a tela (tela4.png - LER a captura e a prova) e
# confere: marcadores de erro capturavel, saida e encerramento.
# Uso: ./testar-gui4.sh [caminho-do-motor]  (padrao: motor-c/propria-c)
set -u
cd "$(dirname "$0")"
RAIZ=$(cd ../.. && pwd)
MOTOR=${1:-$RAIZ/motor-c/propria-c}
export ASAN_OPTIONS=${ASAN_OPTIONS:-detect_leaks=0}
rm -f marcador-erro4.txt marcador-erro4b.txt saida4.txt tela4.png teste.png teste.jpg
python3 - <<'EOF'
from PIL import Image
p = Image.new("RGB", (200, 200))
px = p.load()
for y in range(200):
    for x in range(200):
        if y < 100:
            px[x, y] = (255, 0, 0) if x < 100 else (0, 200, 0)
        else:
            px[x, y] = (0, 0, 255) if x < 100 else (255, 220, 0)
p.save("teste.png")
j = Image.new("RGB", (200, 200))
px = j.load()
for y in range(200):
    for x in range(200):
        px[x, y] = (255, 0, 255) if x < 100 else (0, 220, 220)
j.save("teste.jpg", quality=95)
EOF
Xvfb :99 -screen 0 1024x768x24 >/dev/null 2>&1 &
XVFB_PID=$!
export DISPLAY=:99
sleep 1
"$MOTOR" imagem_gui.propria > saida4.txt 2>&1 &
APP_PID=$!
WID=""
for i in $(seq 1 50); do
    WID=$(xdotool search --name "Teste Imagem" 2>/dev/null | head -1)
    [ -n "$WID" ] && break
    sleep 0.2
done
if [ -z "$WID" ]; then
    echo "FALHOU: a janela 'Teste Imagem' nao apareceu"
    cat saida4.txt
    kill $APP_PID $XVFB_PID 2>/dev/null
    exit 1
fi
sleep 1
import -window root tela4.png 2>/dev/null && echo "captura salva: tela4.png"
eval $(xdotool getwindowgeometry --shell "$WID")
# Botao Fechar em (20, 250) de 80x30: centro (60, 265) relativo.
xdotool mousemove $((X + 60)) $((Y + 265)) click 1
sleep 1
ENC=0
if kill -0 $APP_PID 2>/dev/null; then
    echo "FALHOU: o programa nao encerrou pelo botao Fechar"
    kill $APP_PID 2>/dev/null
else
    echo "OK: o programa encerrou pelo botao Fechar"
    ENC=1
fi
wait $APP_PID 2>/dev/null; RC=$?
echo "--- saida do programa (exit=$RC) ---"
cat saida4.txt
kill $XVFB_PID 2>/dev/null
ERROS=0
if [ "$(cat marcador-erro4.txt 2>/dev/null)" = "erro capturado" ] \
        && [ "$(cat marcador-erro4b.txt 2>/dev/null)" = "erro capturado" ]; then
    echo "OK: arquivo inexistente e formato invalido viraram erro capturavel"
    ERROS=1
else
    echo "FALHOU: marcadores de erro: $(cat marcador-erro4.txt 2>/dev/null) / $(cat marcador-erro4b.txt 2>/dev/null)"
fi
if [ "$ENC" = 1 ] && [ $RC -eq 0 ] && [ "$ERROS" = 1 ] \
        && grep -q "imagens desenhadas" saida4.txt \
        && grep -q "teste imagem encerrado" saida4.txt; then
    echo "RESULTADO: PASSOU"
else
    echo "RESULTADO: FALHOU"
    exit 1
fi
