#!/bin/sh
# sessao-crash.sh - Propria OS (build128, Frente 3): a morte
# do processo do DESKTOP vira pacote de crash, como a dos
# apps desde a build126.
#
# Uso: sessao-crash.sh <codigo-saida> <bytes-do-desktop.log-antes> <inicio-epoch>
#
# Chamado pelo laco do desktop no xinitrc (em segundo plano)
# quando o processo da sessao morre SEM a marca de fim de
# sessao (/tmp/propria-sessao-fim). Na v25.5 a sessao grafica
# do dono reiniciou 4x em ~2 min e nao deixou pacote nenhum -
# o app-vigia nao cobre o desktop. Este script:
#   1. extrai o DELTA do /var/log/desktop.log (o que ESTA
#      sessao escreveu, do byte marcado ate o fim);
#   2. regra de pular: saida 143 (SIGTERM) SEM linha "Erro:"
#      no delta e o reinicio INTENCIONAL das Configuracoes
#      (pkill -f desktop_sessao.propria) - nao e crash, nao
#      monta pacote. Todo o resto anormal monta;
#   3. monta dados/.sistema/crashes/<data-hora>-sessao-grafica/
#      com info.txt (inicio/fim/duracao/codigo ou sinal/
#      versoes dos componentes) e saida.txt (ultimas 80
#      linhas do delta);
#   4. registra no log do dia (desktop|sessao|crash) e na
#      cadeia de eventos;
#   5. espera ~4 s e deixa a marca /tmp/propria-crash - a
#      espera e para a marca cair DEPOIS da limpeza de
#      inicio do desktop relancado (que apaga a marca), para
#      o dialogo "parou inesperadamente" aparecer na sessao
#      nova.
# O script nunca atrapalha a sessao: qualquer falha dele e
# silenciosa - ele so observa.
# Trava de inundacao: um desktop em laco de crash (build
# quebrada) geraria um pacote a cada ~2 s - no aceite da
# build128 foram centenas. Se ja ha pacote da sessao com
# menos de 120 s, registra no log do dia e na cadeia e sai
# SEM pacote novo e SEM a marca do dialogo.
BASE0="/opt/propria/dados/.sistema/crashes"
if [ -d "$BASE0" ] && [ -n "$(find "$BASE0" -maxdepth 1 -name '*-sessao-grafica' -mmin -2 2>/dev/null)" ]; then
  python3 /opt/propria/sistema/logs.py registrar "desktop" "sessao" "crash" "codigo $1 - repetido em menos de 120 s (sem pacote novo)" >/dev/null 2>&1
  python3 /opt/propria/sistema/evento.py registrar "sessao-crash: desktop (codigo $1) - repetido, sem pacote novo" >/dev/null 2>&1
  exit 0
fi
RC="$1"
MARCA="${2:-0}"
INI_S="${3:-0}"
LOG="/var/log/desktop.log"
[ -f "$LOG" ] || exit 0
DELTA="/tmp/.sessao-delta.$$"
tail -c "+$((MARCA + 1))" "$LOG" > "$DELTA" 2>/dev/null || exit 0
if [ "$RC" -eq 143 ] && ! grep -q "Erro:" "$DELTA" 2>/dev/null; then
  rm -f "$DELTA"
  exit 0
fi
FIM_S=$(date +%s)
FIM=$(date '+%Y-%m-%d %H:%M:%S')
INI=$(date -d "@$INI_S" '+%Y-%m-%d %H:%M:%S' 2>/dev/null || echo "?")
BASE="/opt/propria/dados/.sistema/crashes"
PACOTE="$(date '+%Y-%m-%d_%H%M%S')-sessao-grafica"
mkdir -p "$BASE/$PACOTE" 2>/dev/null || { rm -f "$DELTA"; exit 0; }
{
  echo "app: Sessao grafica (desktop)"
  echo "slug: sessao-grafica"
  echo "comando: ./propria-c apps/desktop_sessao.propria"
  echo "inicio: $INI"
  echo "fim: $FIM"
  echo "duracao_s: $((FIM_S - INI_S))"
  if [ "$RC" -gt 128 ]; then
    echo "saida: sinal $((RC - 128)) (codigo $RC)"
  else
    echo "saida: codigo $RC"
  fi
  echo "componentes:"
  for c in motor shell desktop servicos apps; do
    v=$(cat "/opt/propria/dados/.sistema/componentes/$c/versao.txt" 2>/dev/null || cat "/opt/propria/componentes/$c/versao.txt" 2>/dev/null || echo "?")
    echo "  $c: $v"
  done
} > "$BASE/$PACOTE/info.txt" 2>/dev/null
tail -n 80 "$DELTA" > "$BASE/$PACOTE/saida.txt" 2>/dev/null
rm -f "$DELTA"
python3 /opt/propria/sistema/logs.py registrar "desktop" "sessao" "crash" "codigo $RC - pacote $PACOTE" >/dev/null 2>&1
python3 /opt/propria/sistema/evento.py registrar "sessao-crash: desktop (codigo $RC) - pacote $PACOTE" >/dev/null 2>&1
sleep 4
if [ ! -f /tmp/propria-sessao-fim ]; then
  echo "$PACOTE" > /tmp/propria-crash 2>/dev/null
fi
exit 0
