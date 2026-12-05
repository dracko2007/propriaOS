#!/bin/sh
# teste_m1.sh - prova do M1 (build107) com o shell REAL (motor
# 9.6) num namespace: /opt vira tmpfs com um layout minimo.
# Uso: unshare -rm sh teste_m1.sh <repo> <rotulo>
#   <repo> = diretorio do repositorio OTA local (fixture).
REPO="$1"
ROTULO="$2"
W=/home/hatch/workspace
MOTOR=$W/propria-os/build106/comp-motor/opt/propria/propria-c
LD=$W/propria-os/build106/chroot/lib/ld-musl-x86_64.so.1
LIBP=$W/propria-os/build106/chroot/lib:$W/propria-os/build106/chroot/usr/lib

mount -t tmpfs tmpfs /opt
mkdir -p /opt/propria/sistema /opt/propria/dados/.config \
         /opt/propria/dados/.sistema/componentes
mount -t tmpfs tmpfs /opt/propria/dados
mkdir -p /opt/propria/dados/.config /opt/propria/dados/.sistema/componentes
mkdir -p /opt/propria/modulos
cp $W/propria-os/build104/ovl104/opt/propria/modulos/sistema_os.propria /opt/propria/modulos/
cp $W/propria-os/build107/comp-shell/opt/propria/sistema/propria_os.propria /opt/propria/sistema/
cp $W/propria-os/assinatura/chave-publica.pem /opt/propria/sistema/
cp $W/propria-os/build104/ovl104/opt/propria/sistema/evento.py /opt/propria/sistema/ 2>/dev/null
for c in motor desktop apps shell servicos; do
  mkdir -p /opt/propria/dados/.sistema/componentes/$c
done
printf '9.6\n'   > /opt/propria/dados/.sistema/componentes/motor/versao.txt
printf '9.4.0\n' > /opt/propria/dados/.sistema/componentes/desktop/versao.txt
printf '9.3.3\n' > /opt/propria/dados/.sistema/componentes/apps/versao.txt
printf '9.5.4\n' > /opt/propria/dados/.sistema/componentes/shell/versao.txt
printf '9.4.2\n' > /opt/propria/dados/.sistema/componentes/servicos/versao.txt
printf 'repositorio=%s\n' "$REPO" > /opt/propria/dados/.config/atualizar.conf

cd /opt/propria
( printf 'atualizar\n'; sleep 20 ) | \
  PROPRIA_VERIFICACAO=1 timeout 30 "$LD" --library-path "$LIBP" \
  "$MOTOR" /opt/propria/sistema/propria_os.propria > /tmp/m1-saida.txt 2>&1
echo "=== $ROTULO ==="
grep -a "Componente\|sha256\|Atualizacao baixada\|Sistema atualizado\|Erro\|ERRO" /tmp/m1-saida.txt | head -8
SIS=/opt/propria/dados/.sistema
if [ -f "$SIS/manifestos/11.json" ]; then echo "HISTORICO: manifestos/11.json GRAVADO"; else echo "HISTORICO: manifestos/11.json ausente"; fi
if [ -f "$SIS/manifestos/indice.txt" ]; then echo "INDICE: $(cat $SIS/manifestos/indice.txt)"; else echo "INDICE: ausente"; fi
echo "PENDENTES: $(ls $SIS/pendentes 2>/dev/null | tr '\n' ' ')"
