#!/bin/sh
# Propria OS: a sequencia de desligamento em passos (build127,
# Frente 2 - espec do dono na rodada da v25.5).
#
# Uso: energia.sh <desligar|reiniciar|suspender|sair>
#
# Na v25 o notebook dele TRAVOU no meio de um desligar: o log
# do dia parou no "botao-perguntar" e nada depois - nao havia
# como saber ONDE a descida parou. A espec dele, literal: "ao
# clicar em desligar ou reiniciar ou em suspender ou sair,
# deixar o log ser desligado por ultimo: quando estiver tudo
# certo para desligar e nao tiver mais nada, ai sim ele salva
# o log e desliga".
#
# Entao cada acao de energia vira uma SEQUENCIA de passos, e
# cada passo grava a sua linha na trilha persistente
# (dados/.sistema/energia.log) + sync, na hora. A linha final
# ("tudo pronto") so e gravada quando tudo o resto ja parou -
# e so depois dela o comando final (poweroff/reboot/suspender/
# sair) executa. Se travar de novo, a ULTIMA linha da trilha
# nomeia o passo onde a descida parou.
#
# A marca de fim de sessao (/tmp/propria-sessao-fim) continua
# ANTES de derrubar qualquer app (build126): as mortes de apps
# durante a descida NAO sao crashes e nao abrem o dialogo.
# Suspender NAO recebe a marca: a sessao continua depois do
# retorno, e uma marca velha em /tmp calaria os dialogos de
# crash de verdade pelo resto da sessao.
ACAO="$1"
DADOS=/opt/propria/dados
TRILHA="$DADOS/.sistema/energia.log"
mkdir -p "$DADOS/.sistema" 2>/dev/null

passo() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') $ACAO | $1" >> "$TRILHA" 2>/dev/null
    sync
}

passo "pedido recebido"
case "$ACAO" in
    desligar|reiniciar|sair)
        touch /tmp/propria-sessao-fim 2>/dev/null
        passo "marca de fim de sessao gravada"
        ;;
esac

# O servidor da IA e o processo mais pesado da sessao (CPU/RAM
# com o modelo carregado): ele para PRIMEIRO, com espera curta
# e honesta, para nao segurar a descida.
IA_PID="$DADOS/.sistema/ia/llama-server.pid"
if [ -f "$IA_PID" ]; then
    IPID=$(cat "$IA_PID" 2>/dev/null)
    if [ -n "$IPID" ] && kill -0 "$IPID" 2>/dev/null; then
        kill "$IPID" 2>/dev/null
        N=0
        while kill -0 "$IPID" 2>/dev/null && [ $N -lt 6 ]; do
            sleep 1
            N=$((N + 1))
        done
        if kill -0 "$IPID" 2>/dev/null; then
            kill -9 "$IPID" 2>/dev/null
        fi
        passo "servidor da IA parado"
    fi
fi

sync
passo "sincronizacao dos discos feita"
passo "tudo pronto"
sync

case "$ACAO" in
    desligar)
        exec poweroff
        ;;
    reiniciar)
        exec reboot
        ;;
    suspender)
        # o respiro de 1 s do fluxo antigo: o menu/painel
        # termina de fechar antes da RAM congelar.
        sleep 1
        echo mem > /sys/power/state
        ;;
    sair)
        # o respiro de 1 s do fluxo antigo: a janela
        # "Encerrando a sessao..." pinta antes do X cair.
        sleep 1
        killall Xorg 2>/dev/null
        killall X 2>/dev/null
        killall icewm 2>/dev/null
        killall pcmanfm 2>/dev/null
        ;;
esac
