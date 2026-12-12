#!/bin/sh
# app-vigia.sh - Propria OS (build126, Frentes 5 e 10):
# supervisor de TODO app lancado pelo desktop.
#
# Uso: app-vigia.sh <nome-de-exibicao> <slug> <comando...>
#
# O desktop (lancar) roda os apps por este vigia em vez de um
# sh -c solto. O vigia:
#   1. anexa stdout/stderr do app ao log da sessao
#      (/tmp/apps/<slug>.log) - o mesmo destino de antes;
#   2. espera o app terminar e olha o codigo de saida;
#   3. saida LIMPA (0): nao faz mais nada;
#   4. saida ANORMAL (erro ou sinal): monta o PACOTE DE CRASH
#      em dados/.sistema/crashes/<AAAA-MM-DD_HHMMSS>-<slug>/
#      com info.txt (app, comando, inicio, fim, codigo de
#      saida/sinal, versoes dos componentes instalados) e o
#      rabo do log do app (ultimas 60 linhas) - PERSISTENTE,
#      mesmo que o dono nunca toque em "Enviar log" (Frente
#      10: ate a v24, o erro de um app grafico ia para o
#      stderr da sessao e se perdia; o log do dia nao
#      registrava NENHUM crash). Registra o crash no log do
#      dia e na cadeia de eventos, e deixa a marca
#      propria-crash no diretorio por usuario
#      (/tmp/propria-<uid>/, build140) com o nome do pacote: o desktop a
#      ve no tique e mostra o alerta "o app X parou
#      inesperadamente" [Enviar log] [Fechar].
#   5. Se a sessao grafica ja terminou (a marca
#      /tmp/propria-sessao-fim-<uid> existe - logout com apps
#      abertos, o caso do llama-server na v24), o pacote e
#      montado do mesmo jeito, mas a marca de alerta NAO e
#      deixada: ninguem veria o dialogo, e o pacote fica
#      guardado para a coleta pelos canais do dono.
#
# O vigia nunca impede o app de rodar: se qualquer passo
# dele falhar, o app ja rodou - o vigia so observa.
NOME="$1"
SLUG="$2"
shift 2
LOG="/tmp/apps/${SLUG}.log"
mkdir -p /tmp/apps 2>/dev/null
# build138: se o log padrao ja existe de outro usuario (a
# sessao local, de root, lancou o mesmo app antes: 644), o
# redirecionamento abaixo falharia ANTES de o app executar.
# Escolhe um log gravavel por quem esta lancando; em ultimo
# caso o app roda sem log - rodar sem log e melhor que nao
# rodar, que e a promessa do cabecalho deste vigia.
if ! ( >> "$LOG" ) 2>/dev/null; then
  LOG="/tmp/apps/${SLUG}-$(id -u).log"
  if ! ( >> "$LOG" ) 2>/dev/null; then
    LOG=/dev/null
  fi
fi
INI=$(date '+%Y-%m-%d %H:%M:%S')
INI_S=$(date +%s)
# O restante da linha e a LINHA DE COMANDO do app, executada
# por um /bin/sh -c como o lancar sempre fez (ha comandos
# com && - o Instalador - e argumentos com espacos nao sao
# usados por nenhum app da sessao).
/bin/sh -c "$*" >> "$LOG" 2>&1
RC=$?
[ "$RC" -eq 0 ] && exit 0
FIM=$(date '+%Y-%m-%d %H:%M:%S')
FIM_S=$(date +%s)
BASE="/opt/propria/dados/.sistema/crashes"
PACOTE="$(date '+%Y-%m-%d_%H%M%S')-${SLUG}"
mkdir -p "$BASE/$PACOTE" 2>/dev/null || exit 0
{
  echo "app: $NOME"
  echo "slug: $SLUG"
  echo "comando: $*"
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
tail -n 60 "$LOG" > "$BASE/$PACOTE/saida.txt" 2>/dev/null
python3 /opt/propria/sistema/logs.py registrar "apps" "$SLUG" "crash" "codigo $RC - pacote $PACOTE" >/dev/null 2>&1
python3 /opt/propria/sistema/evento.py registrar "app-crash: $NOME (codigo $RC) - pacote $PACOTE" >/dev/null 2>&1
if [ ! -f "/tmp/propria-sessao-fim-$(id -u)" ]; then
  # build140 (auditoria 3.8): a marca de crash sai do nome fixo
  # global /tmp/propria-crash (pre-criavel por qualquer usuario
  # local) para o diretorio por usuario, modo 700. A leitura da
  # marca de fim de sessao acima ja usa o nome por uid
  # (/tmp/propria-sessao-fim-$(id -u), o mesmo do energia.sh).
  MARCADIR="/tmp/propria-$(id -u)"
  if [ -L "$MARCADIR" ]; then rm -f "$MARCADIR"; fi
  mkdir -p "$MARCADIR" 2>/dev/null
  chmod 700 "$MARCADIR" 2>/dev/null
  echo "$PACOTE" > "$MARCADIR/propria-crash" 2>/dev/null
fi
exit 0
