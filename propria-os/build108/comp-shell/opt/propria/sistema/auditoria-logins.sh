#!/bin/sh
# ============================================================
# Propria OS - vigia de logins SSH da auditoria (shell 9.5.3).
#
# Observa o log do sistema (/var/log/messages e auth.log, o
# que existir) e registra cada login SSH aceito pelo Dropbear
# na corrente de eventos (evento.py): "login ssh: <usuario>
# (<metodo>) de <ip>". Comeca do FIM do log (so logins novos;
# reiniciar o vigia nao duplica elos). Arquivos de controle
# em /tmp (somem no boot; o boot seguinte recomeca do fim).
#
# Quem chama: auditoria.sh (iniciar). Nao mexer a mao.
# ============================================================

PIDF=/tmp/auditoria-logins.pid
EVENTO="python3 /opt/propria/sistema/evento.py"

processar_trecho() {
  # $1 = arquivo de log, $2 = arquivo de offset
  LOG=$1
  OFF=$2
  [ -f "$LOG" ] || return 0
  TAM=$(wc -c < "$LOG" 2>/dev/null || echo 0)
  ANT=0
  [ -f "$OFF" ] && ANT=$(cat "$OFF" 2>/dev/null || echo 0)
  case "$ANT" in *[!0-9]*|"") ANT=0 ;; esac
  if [ "$TAM" -lt "$ANT" ]; then ANT=0; fi
  if [ "$TAM" -gt "$ANT" ]; then
    tail -c "+$((ANT + 1))" "$LOG" 2>/dev/null | grep -i "auth succeeded" | \
    while IFS= read -r LINHA; do
      case "$LINHA" in
        *dropbear*|*sshd*)
          USU=$(printf '%s' "$LINHA" | sed -n "s/.*auth succeeded for '\([^']*\)'.*/\1/p")
          DE=$(printf '%s' "$LINHA" | sed -n "s/.* from \([0-9a-fA-F.:]*\).*/\1/p")
          MET=senha
          case "$LINHA" in *[Pp]ubkey*) MET=chave ;; esac
          [ -n "$USU" ] && $EVENTO registrar "login ssh: $USU ($MET) de ${DE:-origem desconhecida}" >/dev/null 2>&1
          ;;
      esac
    done
    echo "$TAM" > "$OFF"
  fi
}

vigia() {
  # Comeca do fim dos logs: logins passados nao viram eventos.
  for L in /var/log/messages /var/log/auth.log; do
    case "$L" in
      *messages) O=/tmp/auditoria-logins.offset ;;
      *)         O=/tmp/auditoria-logins.offset2 ;;
    esac
    [ -f "$L" ] && wc -c < "$L" > "$O" 2>/dev/null
  done
  while true; do
    processar_trecho /var/log/messages /tmp/auditoria-logins.offset
    processar_trecho /var/log/auth.log /tmp/auditoria-logins.offset2
    sleep 5
  done
}

case "$1" in
  iniciar)
    if [ -f "$PIDF" ] && kill -0 "$(cat "$PIDF" 2>/dev/null)" 2>/dev/null; then
      exit 0
    fi
    nohup /bin/sh "$0" vigia >/dev/null 2>&1 &
    echo $! > "$PIDF"
    ;;
  vigia)
    echo $$ > "$PIDF"
    vigia
    ;;
  *) echo "uso: auditoria-logins.sh iniciar" >&2; exit 2 ;;
esac
