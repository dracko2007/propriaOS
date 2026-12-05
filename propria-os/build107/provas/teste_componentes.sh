#!/bin/sh
# teste_componentes.sh - prova do M2 (removidos.txt) DENTRO de
# um namespace de montagem: /opt vira tmpfs, nada toca o host.
# Chamado por: unshare -rm sh teste_componentes.sh
set -e
OTA=/home/hatch/workspace/propria-os/build107/comp-servicos/opt/propria/sistema/ota
OVL=/home/hatch/workspace/propria-os/build104/ovl104/opt/propria/sistema/ota
mount -t tmpfs tmpfs /opt
mkdir -p /opt/propria/dados /opt/propria/sistema/ota
mount -t tmpfs tmpfs /opt/propria/dados
cp "$OTA/componentes.py" /opt/propria/sistema/ota/
cp "$OVL/ota_comum.py" /opt/propria/sistema/ota/

# "imagem" pre-existente (alvos na raiz falsa)
mkdir -p /opt/propria/sistema/sub /opt/propria/dados/.sistema/componentes/teste/opt/propria/sistema/sub
echo velho > /opt/propria/sistema/obsoleto.py
echo velho > /opt/propria/sistema/vivo.py
echo segredo > /opt/propria/sistema/sub/diretorio-marcador.txt

# componente de teste: entrega vivo.py (novo), novo.py e sub/keep.py
C=/opt/propria/dados/.sistema/componentes/teste
printf '9.9.9\n' > "$C/versao.txt"
echo novo > "$C/opt/propria/sistema/vivo.py"
echo novo > "$C/opt/propria/sistema/novo.py"
echo keep > "$C/opt/propria/sistema/sub/keep.py"
cat > "$C/removidos.txt" <<'EOF'
# aposenta o script obsoleto da imagem
opt/propria/sistema/obsoleto.py
../etc/passwd
/etc/passwd
etc/passwd
opt/propria/sistema/sub
EOF

python3 /opt/propria/sistema/ota/componentes.py
echo "--- resultados:"
[ ! -e /opt/propria/sistema/obsoleto.py ] && echo "OK removido: obsoleto.py" || echo "FALHA: obsoleto.py continua"
grep -q novo /opt/propria/sistema/vivo.py && echo "OK sombreado: vivo.py (conteudo novo)"
[ -f /opt/propria/sistema/novo.py ] && echo "OK copiado: novo.py"
[ -d /opt/propria/sistema/sub ] && [ -f /opt/propria/sistema/sub/diretorio-marcador.txt ] && echo "OK diretorio preservado: sub/"
[ -f /opt/propria/sistema/sub/keep.py ] && echo "OK copiado: sub/keep.py"
grep -q "remocao RECUSADA" /opt/propria/dados/.sistema/ota.log && echo "OK recusas registradas no ota.log:"
grep "remocao RECUSADA\|removido da raiz" /opt/propria/dados/.sistema/ota.log | sed 's/^/    /'
