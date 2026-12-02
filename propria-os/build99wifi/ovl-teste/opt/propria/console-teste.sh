#!/bin/sh
# Propria OS Terminal - console da imagem de TESTE (nao vai na de
# producao): shell root direto no tty1/ttyS0 para dirigir os testes.
echo ""
echo "=== Propria OS Terminal - MODO TESTE (console root sem senha) ==="
echo "Sessao grafica no vt7 (Ctrl+Alt+F7). Diagnostico livre."
cd /opt/propria
exec /bin/sh -l
