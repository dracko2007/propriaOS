#!/bin/sh
# traps109.sh - provas do ADENDO 3 (remocao garantida dos .tmp
# sob interrupcao):
#  (1) aplicar-senha.sh: TERM no meio da janela em que
#      usuarios.shadow.tmp existe (chmod stubado dormindo).
#      109: o trap apaga o tmp. 108 (sem trap): o tmp fica.
#  (2) rede.sh conectar: copia INSTRUMENTADA (sleep injetado
#      entre o trap e a leitura - so na copia de teste) morta
#      com TERM nessa janela. 109: o trap apaga o arquivo de
#      conexao. 108 (sem trap): o arquivo fica.
#  (3) evidencia de leitura: as linhas de trap nos arquivos
#      entregues.
V=/tmp/h109/vereditos-traps.txt
: > "$V"
diga() { echo "$*" | tee -a "$V"; }
P=/home/hatch/workspace/propria-os/build109/provas
APL109=/home/hatch/workspace/propria-os/build109/comp-shell/opt/propria/sistema/aplicar-senha.sh
APL108=/home/hatch/workspace/propria-os/build108/comp-shell/opt/propria/sistema/aplicar-senha.sh
REDE109F=/home/hatch/workspace/propria-os/build109/comp-shell/opt/propria/sistema/rede.sh
REDE108F=/home/hatch/workspace/propria-os/build108/comp-shell/opt/propria/sistema/rede.sh

# ---------- (1) aplicar-senha.sh sob TERM ----------
for VER in 108 109; do
  eval APL=\$APL$VER
  D=/tmp/i109-trap-$VER; rm -rf "$D"; mkdir -p "$D/dados/.config" "$D/stubs"
  printf '#!/bin/sh\nsleep 3\nexit 0\n' > "$D/stubs/chmod"; chmod +x "$D/stubs/chmod"
  printf '#!/bin/sh\nexit 0\n' > "$D/stubs/smbpasswd"; chmod +x "$D/stubs/smbpasswd"
  printf 'SenhaDoNas!109\n' > "$D/senha.txt"
  setsid env PROPRIA_BASE_DADOS="$D/dados" PROPRIA_MODO_ALVO=1 \
    PATH="$D/stubs:/usr/bin:/bin" sh "$APL" < "$D/senha.txt" > "$D/out.txt" 2>&1 &
  PID=$!
  PGID=$(ps -o pgid= -p "$PID" 2>/dev/null | tr -d ' ')
  [ -n "$PGID" ] || PGID=$PID
  n=0
  while [ ! -e "$D/dados/.config/usuarios.shadow.tmp" ] && [ $n -lt 50 ]; do
    sleep 0.1; n=$((n + 1))
  done
  if [ ! -e "$D/dados/.config/usuarios.shadow.tmp" ]; then
    diga "INCONCLUSIVO(1-$VER): a janela do tmp nao foi alcancada"
    kill -KILL -$PGID 2>/dev/null; wait $PID 2>/dev/null
    continue
  fi
  kill -TERM -$PGID 2>/dev/null
  wait $PID 2>/dev/null
  sleep 0.3
  if [ -e "$D/dados/.config/usuarios.shadow.tmp" ]; then
    diga "-- (1) TERM com usuarios.shadow.tmp aberto [$VER]: tmp FICOU em .config"
  else
    diga "-- (1) TERM com usuarios.shadow.tmp aberto [$VER]: tmp APAGADO"
  fi
  pkill -KILL -g $PGID 2>/dev/null
done

# ---------- (2) rede.sh instrumentado sob TERM ----------
instrumenta() { # origem destino ancora
  python3 - "$1" "$2" "$3" <<'EOF'
import sys
orig, dest, ancora = sys.argv[1], sys.argv[2], sys.argv[3]
linhas = open(orig, encoding="utf-8").read().splitlines(keepends=True)
saiu = []
for l in linhas:
    saiu.append(l)
    if ancora in l:
        saiu.append("sleep 5 # INSTRUMENTACAO DE TESTE (so nesta copia)\n")
open(dest, "w", encoding="utf-8").writelines(saiu)
EOF
}
instrumenta "$REDE109F" /tmp/rede-instr-109.sh "trap 'exit 1' INT TERM"
instrumenta "$REDE108F" /tmp/rede-instr-108.sh "conectar)"
for VER in 108 109; do
  rm -f /tmp/h109/wpa-gerado.conf /tmp/h109/saida.txt /tmp/h109/erros.txt
  printf 'ssid=CasaTeste\nsenha=Segredo109!\n' > /tmp/h109/entrada.txt
  REDE109=/tmp/rede-instr-$VER.sh STUBS109=stubs MODO109=arquivo \
    setsid unshare -rm sh "$P/dentro.sh" >/dev/null 2>&1 &
  PID=$!
  PGID=$(ps -o pgid= -p "$PID" 2>/dev/null | tr -d ' ')
  [ -n "$PGID" ] || PGID=$PID
  sleep 2
  kill -TERM -$PGID 2>/dev/null
  wait $PID 2>/dev/null
  sleep 0.3
  pkill -KILL -g $PGID 2>/dev/null
  if [ -e /tmp/h109/entrada.txt ]; then
    diga "-- (2) TERM na janela trap->leitura [$VER]: arquivo de conexao FICOU"
  else
    diga "-- (2) TERM na janela trap->leitura [$VER]: arquivo de conexao APAGADO"
  fi
done

# ---------- (3) evidencia nos arquivos entregues ----------
diga "-- (3) traps nos arquivos entregues (build109):"
grep -n "trap" "$APL109" | sed 's/^/   aplicar-senha.sh:/' | tee -a "$V"
grep -n "trap" "$REDE109F" | sed 's/^/   rede.sh:/' | tee -a "$V"
diga "== fim (traps)"
