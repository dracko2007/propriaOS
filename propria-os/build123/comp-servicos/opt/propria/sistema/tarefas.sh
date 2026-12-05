#!/bin/sh
# tarefas.sh - Propria OS (build120): sobe o servidor estatico
# do app Tarefas de Matematica (apps-web/tarefas/) na porta
# 8085, SO em 127.0.0.1 - o app abre no Firefox local e nas
# sessoes do terminal (xrdp), nao na rede.
#
#   tarefas.sh boot    chamado do 40-midia.start a cada boot
#   tarefas.sh estado  rodando=sim|nao arquivos=N
#
# O servidor e o darkhttpd que ja vem na imagem (o mesmo da
# midia, porta 8081) - nenhum pacote novo.
DIR=/opt/propria/apps-web/tarefas
PIDARQ=/tmp/darkhttpd-tarefas.pid
LOG=/opt/propria/dados/.sistema/tarefas.log

vivo() { [ -f "$PIDARQ" ] && kill -0 "$(cat "$PIDARQ" 2>/dev/null)" 2>/dev/null; }

case "${1:-}" in
boot)
    [ -f "$DIR/index.html" ] || exit 0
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
    ;;
estado)
    N=$(find "$DIR" -type f 2>/dev/null | wc -l)
    printf 'rodando=%s arquivos=%s\n' "$(vivo && echo sim || echo nao)" "${N:-0}"
    ;;
*)
    echo "uso: tarefas.sh boot|estado" >&2
    exit 2
    ;;
esac
