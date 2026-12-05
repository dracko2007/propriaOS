#!/bin/sh
# verificar2.sh - roda a instancia de verificacao do OTA (a
# mesma que o boot/desktop disparam) e devolve o estado.
D=/opt/propria/dados
R=/tmp/res-verificar2.txt
{
cd /opt/propria && printf 'atualizar verificar\nsair\n' | PROPRIA_VERIFICACAO=1 ./propria-c sistema/propria_os.propria > /tmp/verif.log 2>&1
echo "== verif.log (cauda)"
tail -5 /tmp/verif.log
echo "== atualizacao-disponivel.txt"
cat $D/.sistema/atualizacao-disponivel.txt
echo "VERIFICAR2-FIM"
} > $R 2>&1
wget -qO- --post-file=$R http://10.0.2.2:8898/res-verificar2.txt
