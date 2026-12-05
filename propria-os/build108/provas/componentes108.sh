#!/bin/sh
# componentes108.sh - prova do L (build108: realpath do DIRETORIO
# PAI no removidos.txt) dentro de namespace de montagem: /opt
# vira tmpfs, nada toca o host. Chamado por:
#   unshare -rm sh componentes108.sh <dir-ota-da-arvore>
# Casos novos alem dos do build107:
#   E) symlink OBSOLETO listado -> o LINK e removido e o
#      destino (fora do territorio) fica INTACTO.
#   F) arquivo sob DIRETORIO-symlink que aponta para fora ->
#      remocao RECUSADA e o arquivo de fora fica INTACTO.
#      (No build107 este caso APAGAVA o arquivo de fora.)
set -e
OTA="$1"
OVL=/home/hatch/workspace/propria-os/build104/ovl104/opt/propria/sistema/ota
mount -t tmpfs tmpfs /opt
mkdir -p /opt/propria/dados /opt/propria/sistema/ota
mount -t tmpfs tmpfs /opt/propria/dados
cp "$OTA/componentes.py" /opt/propria/sistema/ota/
cp "$OVL/ota_comum.py" /opt/propria/sistema/ota/

# "imagem" pre-existente (alvos na raiz falsa)
mkdir -p /opt/propria/sistema/sub /opt/propria/fora \
         /opt/propria/dados/.sistema/componentes/teste/opt/propria/sistema/sub \
         /opt/propria/dados/.sistema/componentes/teste/opt/propria/sistema/atalho
echo velho > /opt/propria/sistema/obsoleto.py
echo velho > /opt/propria/sistema/vivo.py
echo segredo > /opt/propria/sistema/sub/diretorio-marcador.txt
# E: symlink obsoleto apontando para FORA do territorio
echo fora > /opt/propria/fora/destino-do-link.txt
ln -s /opt/propria/fora/destino-do-link.txt /opt/propria/sistema/link-velho
# F: diretorio-symlink apontando para fora, com segredo dentro
echo segredo-fora > /opt/propria/fora/segredo.txt
ln -s /opt/propria/fora /opt/propria/sistema/atalho

# componente de teste
C=/opt/propria/dados/.sistema/componentes/teste
printf '9.9.9\n' > "$C/versao.txt"
echo novo > "$C/opt/propria/sistema/vivo.py"
echo novo > "$C/opt/propria/sistema/novo.py"
echo keep > "$C/opt/propria/sistema/sub/keep.py"
echo entrega > "$C/opt/propria/sistema/atalho/entrega.txt"
cat > "$C/removidos.txt" <<'EOF'
opt/propria/sistema/obsoleto.py
opt/propria/sistema/link-velho
opt/propria/sistema/atalho/segredo.txt
../etc/passwd
/etc/passwd
etc/passwd
opt/propria/sistema/sub
EOF

python3 /opt/propria/sistema/ota/componentes.py
echo "--- resultados:"
[ ! -e /opt/propria/sistema/obsoleto.py ] && echo "OK removido: obsoleto.py" || echo "FALHA: obsoleto.py continua"
grep -q novo /opt/propria/sistema/vivo.py && echo "OK sombreado: vivo.py"
[ ! -L /opt/propria/sistema/link-velho ] && echo "OK removido: link-velho (o symlink)" || echo "FALHA: link-velho continua"
[ -f /opt/propria/fora/destino-do-link.txt ] && echo "OK destino do link intacto" || echo "FALHA: destino do link sumiu"
if [ -f /opt/propria/fora/segredo.txt ]; then
  echo "OK protegido: segredo.txt sob diretorio-symlink INTACTO"
else
  echo "FALHA: segredo.txt sob diretorio-symlink foi APAGADO"
fi
[ -d /opt/propria/sistema/sub ] && [ -f /opt/propria/sistema/sub/diretorio-marcador.txt ] && echo "OK diretorio preservado: sub/"
grep "remocao RECUSADA\|removido da raiz" /opt/propria/dados/.sistema/ota.log | sed 's/^/    /' || true
