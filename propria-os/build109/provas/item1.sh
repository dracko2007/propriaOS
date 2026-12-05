#!/bin/sh
# item1.sh - provas do ITEM 1 (ciclo de vida dos .tmp de
# senha), rodando o codigo REAL das arvores:
#  (a) usuarios.py: o tmp some em TODOS os retornos (finally)
#  (b) instalar.py: diferencial 108 x 109 - excecao na
#      leitura da senha deixava o tmp do Wi-Fi para tras
#  (c) aplicar-senha.sh: diferencial 108 x 109 - cadeia
#      quebrada (mv falhando) deixava usuarios.shadow.tmp
#      esquecido em .config; o trap do 109 apaga
#  (d) backup.py (109): ciclo real com blkid/mount stubados -
#      *.tmp de .config NAO entra no backup; *.tmp de midia
#      (arquivo legitimo do usuario) ENTRA (exclusao escopada)
V=/tmp/h109/vereditos-item1.txt
: > "$V"
diga() { echo "$*" | tee -a "$V"; }
USU109=/home/hatch/workspace/propria-os/build109/comp-shell/opt/propria/sistema/usuarios.py
APL109=/home/hatch/workspace/propria-os/build109/comp-shell/opt/propria/sistema/aplicar-senha.sh
APL108=/home/hatch/workspace/propria-os/build108/comp-shell/opt/propria/sistema/aplicar-senha.sh
INS109=/home/hatch/workspace/propria-os/build109/comp-servicos/opt/propria/sistema/instalador/instalar.py
INS108=/home/hatch/workspace/propria-os/build108/comp-servicos/opt/propria/sistema/instalador/instalar.py
BAK109=/home/hatch/workspace/propria-os/build109/comp-servicos/opt/propria/sistema/backup.py

# ---------- (a) usuarios.py ----------
D=/tmp/i109-usu; rm -rf "$D"; mkdir -p "$D/dados"
printf 'SenhaForte!109\n' > "$D/tmp-senha"; chmod 600 "$D/tmp-senha"
PROPRIA_BASE_DADOS="$D/dados" python3 "$USU109" criar 'Nome Invalido!' "$D/tmp-senha" >/dev/null 2>&1
[ -e "$D/tmp-senha" ] && diga "FALHA(a1): tmp ficou (retorno por nome invalido)" || diga "OK(a1): tmp apagado no retorno por nome invalido (antes da leitura)"
printf 'com:doispontos\n' > "$D/tmp-senha"; chmod 600 "$D/tmp-senha"
PROPRIA_BASE_DADOS="$D/dados" python3 "$USU109" criar nomeok "$D/tmp-senha" >/dev/null 2>&1
[ -e "$D/tmp-senha" ] && diga "FALHA(a2): tmp ficou (retorno por senha invalida)" || diga "OK(a2): tmp apagado no retorno por senha invalida (depois da leitura)"

# ---------- (b) instalar.py ----------
for VER in 108 109; do
  eval INS=\$INS$VER
  D=/tmp/i109-inst-$VER; rm -rf "$D"; mkdir -p "$D/senha-dir"
  printf 'wifiSegredo109\n' > "$D/wifi.tmp"
  printf 'disco=sdb\nconfirmacao=sdb\nstatus=%s/status.txt\narquivo_senha=%s/senha-dir\narquivo_wifi=%s/wifi.tmp\n' "$D" "$D" "$D" > "$D/plano.ini"
  python3 "$INS" "$D/plano.ini" >/dev/null 2>&1
  if [ -e "$D/wifi.tmp" ]; then R_WIFI="wifi.tmp FICOU"; else R_WIFI="wifi.tmp apagado"; fi
  if [ -e "$D/plano.ini" ]; then R_PLANO="plano FICOU"; else R_PLANO="plano apagado"; fi
  diga "-- (b) excecao na leitura da senha [$VER]: $R_WIFI; $R_PLANO"
  # caminho de validacao (sem excecao): confirmacao errada
  printf 'senhaSistema109\n' > "$D/senha.tmp"; printf 'wifiSegredo109\n' > "$D/wifi.tmp"
  printf 'disco=sdb\nconfirmacao=ERRADA\nstatus=%s/status.txt\narquivo_senha=%s/senha.tmp\narquivo_wifi=%s/wifi.tmp\n' "$D" "$D" "$D" > "$D/plano.ini"
  python3 "$INS" "$D/plano.ini" >/dev/null 2>&1
  [ -e "$D/senha.tmp" ] || [ -e "$D/wifi.tmp" ] && diga "FALHA(b-$VER): tmp ficou no caminho de validacao" || diga "OK(b-$VER): tmps apagados no caminho de validacao (erro de confirmacao)"
done

# ---------- (c) aplicar-senha.sh ----------
for VER in 108 109; do
  eval APL=\$APL$VER
  D=/tmp/i109-apl-$VER; rm -rf "$D"; mkdir -p "$D/dados/.config" "$D/stubs"
  printf '#!/bin/sh\nexit 1\n' > "$D/stubs/mv"; chmod +x "$D/stubs/mv"
  printf '#!/bin/sh\nexit 0\n' > "$D/stubs/smbpasswd"; chmod +x "$D/stubs/smbpasswd"
  printf 'SenhaDoNas!109\n' | PROPRIA_BASE_DADOS="$D/dados" PROPRIA_MODO_ALVO=1 PATH="$D/stubs:/usr/bin:/bin" sh "$APL" >/dev/null 2>&1
  if [ -e "$D/dados/.config/usuarios.shadow.tmp" ]; then
    diga "-- (c) mv falhando [$VER]: usuarios.shadow.tmp FICOU esquecido em .config"
  else
    diga "-- (c) mv falhando [$VER]: usuarios.shadow.tmp NAO ficou em .config"
  fi
done
# caminho feliz do 109 (sem stub de mv): shadow gravado, tmp fora
D=/tmp/i109-apl-feliz; rm -rf "$D"; mkdir -p "$D/dados/.config" "$D/stubs"
printf '#!/bin/sh\nexit 0\n' > "$D/stubs/smbpasswd"; chmod +x "$D/stubs/smbpasswd"
printf 'SenhaDoNas!109\n' | PROPRIA_BASE_DADOS="$D/dados" PROPRIA_MODO_ALVO=1 PATH="$D/stubs:/usr/bin:/bin" sh "$APL109" >/dev/null 2>&1
if [ -f "$D/dados/.config/usuarios.shadow" ] && grep -q '^nas:' "$D/dados/.config/usuarios.shadow" && [ ! -e "$D/dados/.config/usuarios.shadow.tmp" ]; then
  diga "OK(c-feliz): shadow gravado com a linha do nas e nenhum tmp restante"
else
  diga "FALHA(c-feliz): shadow/tmp fora do esperado"
fi

# ---------- (d) backup.py ----------
D=/tmp/i109-bak; rm -rf "$D"; mkdir -p "$D/dados/.config" "$D/dados/midia" "$D/dados/arquivos" "$D/stubs"
printf 'intervalo_dias=7\nativado=sim\n' > "$D/dados/.config/backup.conf"
printf 'wifi_ssid=Casa\nwifi_senha=segredo\n' > "$D/dados/.config/rede.conf"
printf 'nas:$6$hashfake:19000:0:99999:7:::\n' > "$D/dados/.config/usuarios.shadow"
printf 'nas:$6$hashfake:19000:0:99999:7:::\n' > "$D/dados/.config/usuarios.shadow.tmp"
printf 'FILME' > "$D/dados/midia/filme.mkv"
printf 'RASCUNHO DO USUARIO' > "$D/dados/midia/rascunho.tmp"
printf 'NOTA' > "$D/dados/arquivos/nota.txt"
printf '#!/bin/sh\necho "/dev/fake0: LABEL=\\"PROPRIA_BACKUP\\" TYPE=\\"ext4\\""\n' > "$D/stubs/blkid"
printf '#!/bin/sh\nexit 0\n' > "$D/stubs/mount"
printf '#!/bin/sh\nexit 0\n' > "$D/stubs/umount"
chmod +x "$D/stubs/"*
mkdir -p /mnt/backup; rm -rf /mnt/backup/backup-*
SAIDA=$(PROPRIA_BASE_DADOS="$D/dados" PATH="$D/stubs:/usr/bin:/bin" python3 "$BAK109" ciclo --forcar 2>&1 | tail -1)
diga "-- (d) backup: $SAIDA"
BK=$(ls -d /mnt/backup/backup-* 2>/dev/null | head -1)
if [ -n "$BK" ]; then
  [ -f "$BK/.config/rede.conf" ] && diga "OK(d): rede.conf copiado" || diga "FALHA(d): rede.conf nao copiado"
  [ -f "$BK/.config/usuarios.shadow" ] && diga "OK(d): usuarios.shadow copiado" || diga "FALHA(d): usuarios.shadow nao copiado"
  [ -e "$BK/.config/usuarios.shadow.tmp" ] && diga "FALHA(d): usuarios.shadow.tmp ENTROU no backup" || diga "OK(d): usuarios.shadow.tmp FORA do backup"
  [ -f "$BK/midia/rascunho.tmp" ] && diga "OK(d): *.tmp de midia (arquivo do usuario) copiado - exclusao so em .config" || diga "FALHA(d): *.tmp de midia foi excluido indevidamente"
  [ -f "$BK/backup-info.txt" ] && diga "OK(d): backup-info.txt presente" || diga "FALHA(d): sem backup-info.txt"
else
  diga "FALHA(d): nenhuma pasta de backup criada"
fi
rm -rf /mnt/backup/backup-*
diga "== fim (item1)"
