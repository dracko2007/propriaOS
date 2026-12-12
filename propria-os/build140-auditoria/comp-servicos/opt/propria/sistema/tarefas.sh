#!/bin/sh
# tarefas.sh - Propria OS (build120; build135/F4): sobe o app
# Tarefas de Matematica no Firefox local e nas sessoes do
# terminal (xrdp), SO em 127.0.0.1 - nada disto vai para a rede.
#
#   tarefas.sh boot    chamado do 40-midia.start a cada boot
#   tarefas.sh estado  rodando=sim|nao api=sim|nao arquivos=N
#
# Dois processos:
#  - darkhttpd (o mesmo da midia) serve o estatico em :8085;
#  - tarefas-api.py (Python stdlib) serve a API local em :9000 -
#    EXATAMENTE a base que o bundle do app procura
#    (API_BASE=http://127.0.0.1:9000). Sem ela, o fluxo do
#    Professor esperava o timeout de 8 s do /api/professor/
#    exercises a cada licao (a lentidao de ~10 s da build135).
# A API e independente: se ela falhar, o estatico continua no ar
# e o app degrada para o banco local dele, como sempre fez.
#
# Caminhos podem ser sobrepostos por variaveis de ambiente
# (TAREFAS_DIR, TAREFAS_DADOS, TAREFAS_API) - usado nos testes
# fora do OS; sem elas valem os caminhos da imagem.
DIR=${TAREFAS_DIR:-/opt/propria/apps-web/tarefas}
DADOS=${TAREFAS_DADOS:-/opt/propria/dados}
API=${TAREFAS_API:-/opt/propria/sistema/tarefas-api.py}
# build140 (auditoria 3.8): pidfiles em diretorio POR USUARIO,
# modo 700 - os nomes fixos em /tmp eram gravaveis/pre-criaveis
# por qualquer usuario local (TOCTOU e desvio de escrita).
PIDDIR="/tmp/propria-$(id -u)"
if [ -L "$PIDDIR" ]; then rm -f "$PIDDIR"; fi
mkdir -p "$PIDDIR" 2>/dev/null
chmod 700 "$PIDDIR" 2>/dev/null
PIDARQ="$PIDDIR/darkhttpd-tarefas.pid"
APIPID="$PIDDIR/tarefas-api.pid"
LOG="$DADOS/.sistema/tarefas.log"
APILOG="$DADOS/.sistema/tarefas-api.log"

vivo() { [ -f "$PIDARQ" ] && kill -0 "$(cat "$PIDARQ" 2>/dev/null)" 2>/dev/null; }
api_viva() { [ -f "$APIPID" ] && kill -0 "$(cat "$APIPID" 2>/dev/null)" 2>/dev/null; }

case "${1:-}" in
boot)
    [ -f "$DIR/index.html" ] || exit 0
    mkdir -p "$DADOS/.sistema" 2>/dev/null
    if ! vivo; then
        # SEM --pidfile: neste ambiente o darkhttpd daemonizado
        # via --pidfile morre logo apos subir (aceite build120:
        # o processo nao ficava de pe e a porta 8085 recusava).
        # O padrao que funciona e o do servidor de midia (8081):
        # fundo simples, com o pid guardado pela gente.
        rm -f "$PIDARQ"
        darkhttpd "$DIR" --port 8085 --addr 127.0.0.1 \
            >>"$LOG" 2>&1 &
        echo $! > "$PIDARQ"
        echo "$(date '+%H:%M:%S') tarefas: servidor em 127.0.0.1:8085" >> "$LOG" 2>/dev/null
    fi
    # API local (:9000): mesmo padrao de fundo + pid proprio e
    # log proprio. Falha aqui NUNCA derruba o estatico acima.
    if [ -f "$API" ] && ! api_viva; then
        rm -f "$APIPID"
        nohup python3 "$API" >>"$APILOG" 2>&1 &
        echo $! > "$APIPID"
        echo "$(date '+%H:%M:%S') tarefas-api: processo lancado (127.0.0.1:9000)" >> "$APILOG" 2>/dev/null
    fi
    ;;
estado)
    N=$(find "$DIR" -type f 2>/dev/null | wc -l)
    printf 'rodando=%s api=%s arquivos=%s\n' "$(vivo && echo sim || echo nao)" "$(api_viva && echo sim || echo nao)" "${N:-0}"
    ;;
*)
    echo "uso: tarefas.sh boot|estado" >&2
    exit 2
    ;;
esac
