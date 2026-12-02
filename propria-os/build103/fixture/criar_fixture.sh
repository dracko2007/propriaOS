#!/bin/sh
# build103: cria o disco fixture PROPRIA_DADOS (3 GiB) no estado
# "sistema no v8" para o aceite do shell 9.5.2 / OTA v9.
# NAO toca em build100/repo (producao) nem em build101/build102.
# Uso: sh criar_fixture.sh   (roda no host, como root)
set -e
BASE=/home/hatch/workspace/propria-os/build103
REPO100=/home/hatch/workspace/propria-os/build100/repo
STAGE=$BASE/fixture/staging
IMG=$BASE/fixture/dados-952.img
SHA_V8=aa36358b4c45e1e3232eb51e3ac4179d0b938878dc80f81760251cf91a72052e

rm -rf "$STAGE" "$IMG"
mkdir -p "$STAGE/.config" "$STAGE/.sistema/manifestos" "$STAGE/.sistema/componentes"

printf 'repositorio=http://10.0.2.2:8903/repo\n' > "$STAGE/.config/atualizar.conf"
: > "$STAGE/.config/senha-definida"

cp "$REPO100/manifesto.json" "$STAGE/.sistema/manifestos/8.json"
printf '8.json=%s\n' "$SHA_V8" > "$STAGE/.sistema/manifestos/indice.txt"

for c in apps desktop motor servicos shell; do
  case $c in
    apps) F=apps-9.3.1.tar.gz;;
    desktop) F=desktop-9.2.2.tar.gz;;
    motor) F=motor-9.4.tar.gz;;
    servicos) F=servicos-9.4.0.tar.gz;;
    shell) F=shell-9.5.1.tar.gz;;
  esac
  mkdir -p "$STAGE/.sistema/componentes/$c"
  tar --no-same-owner -xzf "$REPO100/$F" -C "$STAGE/.sistema/componentes/$c"
  echo "$c: $(cat "$STAGE/.sistema/componentes/$c/versao.txt")"
done

# --- Gancho de TESTE (somente fixture): AP Wi-Fi falso a cada boot.
# Copia os scripts do build101 para dentro do componente servicos
# semeado e acrescenta o lancamento no fim do 40-midia.start (o
# starter da imagem, substituido por este componente; roda depois
# do sombreamento 02, com o disco de dados montado e o
# wpa_supplicant do shell ja sombreado).
mkdir -p "$STAGE/.sistema/componentes/servicos/opt/propria/sistema/teste-ap"
cp /home/hatch/workspace/propria-os/build101/ap-teste.sh \
   /home/hatch/workspace/propria-os/build101/dhcp-teste.py \
   "$STAGE/.sistema/componentes/servicos/opt/propria/sistema/teste-ap/"
cat >> "$STAGE/.sistema/componentes/servicos/etc/local.d/40-midia.start" <<'EOF'

# TESTE build103 (fixture apenas, nunca no repo/producao): sobe o
# AP Wi-Fi falso a cada boot para o aceite do comando wifi. Os
# scripts vivem neste componente semeado (sombreado em 02) e sao
# copiados para /tmp antes de rodar.
if [ -f /opt/propria/sistema/teste-ap/ap-teste.sh ]; then
  cp /opt/propria/sistema/teste-ap/ap-teste.sh /opt/propria/sistema/teste-ap/dhcp-teste.py /tmp/ 2>/dev/null
  nohup /bin/sh /tmp/ap-teste.sh > /opt/propria/dados/.sistema/ap-boot.log 2>&1 &
  echo "teste-ap: AP falso iniciando em segundo plano (log: dados/.sistema/ap-boot.log)"
fi
EOF
sh -n "$STAGE/.sistema/componentes/servicos/etc/local.d/40-midia.start" && echo "40-midia.start: sintaxe OK"

mkfs.ext4 -q -L PROPRIA_DADOS -d "$STAGE" "$IMG" 3G
ls -la "$IMG"
debugfs -R "ls -l /" "$IMG" 2>/dev/null
debugfs -R "ls -l /.sistema/componentes" "$IMG" 2>/dev/null
echo "FIXTURE PRONTO: $IMG"
