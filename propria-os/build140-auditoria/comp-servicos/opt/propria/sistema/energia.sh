#!/bin/sh
# Propria OS: a sequencia de desligamento em passos (build127,
# Frente 2 - espec do dono na rodada da v25.5).
#
# Uso: energia.sh <desligar|reiniciar|suspender|sair>
#
# (Cabecalho original da build127 preservado no componente: cada
# passo grava a sua linha na trilha persistente
# dados/.sistema/energia.log + sync, na hora; a linha final
# "tudo pronto" so e gravada quando tudo o resto ja parou; a
# marca /tmp/propria-sessao-fim-<uid> vem ANTES de derrubar qualquer
# app; suspender NAO recebe a marca.)
#
# build138 (F2, diagnostico S2): ESTE SCRIPT RODA COMO O USUARIO
# DA SESSAO que clicou - na sessao remota (xrdp) e o usuario
# comum, nao root. Como usuario comum, NADA do caminho antigo
# funcionava, e tudo falhava MUDO:
#   - a trilha mora em dados/.sistema, diretorio criado e
#     mantido por processos root (modo 755, arquivos 644): o
#     append do passo() falhava e o erro ia para /dev/null;
#   - o `exec poweroff`/`reboot` final e o openrc-shutdown do
#     Alpine, que exige uid 0; nao ha doas/sudo/polkit/elogind
#     em nenhuma arvore da imagem;
#   - o `echo mem > /sys/power/state` idem (arquivo 644 root);
#   - o ramo "sair" matava Xorg/X, que nao existem na sessao
#     Xvnc, e nao encerrava o laco do sessao-remota.sh.
# Desenho da correcao (padrao da casa: marca + consumidor root):
#   - desligar/reiniciar/suspender como NAO-root: este script
#     grava um PEDIDO validavel em
#     dados/.sistema/energia-pedidos/<usuario>.pedido (diretorio
#     1777 criado pelo vigia root) e sai com codigo 0. Quem
#     executa a sequencia inteira, como root, e o
#     energia-vigia.sh (laco de servicos). A trilha passa a ser
#     gravada por ele, como root - e volta a existir tambem
#     para pedidos remotos.
#   - sair NAO precisa de root: e resolvido dentro da propria
#     sessao (ver o ramo sair abaixo).
#   - como root, o comportamento e EXATAMENTE o da build127.
ACAO="$1"
DADOS=/opt/propria/dados
TRILHA="$DADOS/.sistema/energia.log"
PEDIDOS="$DADOS/.sistema/energia-pedidos"
mkdir -p "$DADOS/.sistema" 2>/dev/null

passo() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') $ACAO | $1" >> "$TRILHA" 2>/dev/null
    sync
}

# ---------- caminho do pedido (sessao de usuario comum) ----------
# So as acoes de MAQUINA passam pelo vigia. O pedido e um arquivo
# por usuario, escrito de forma atomica (tmp + mv no mesmo
# diretorio): o vigia valida dono do arquivo == usuario declarado
# == nome do arquivo, acao na lista fechada e frescor (<= 120 s).
if [ "$(id -u)" != "0" ]; then
    case "$ACAO" in
        desligar|reiniciar|suspender)
            USU=$(id -un)
            touch "/tmp/propria-sessao-fim-$(id -u)" 2>/dev/null
            if [ -d "$PEDIDOS" ]; then
                TMP="$PEDIDOS/.$USU.tmp.$$"
                {
                    echo "acao=$ACAO"
                    echo "usuario=$USU"
                    echo "quando=$(date +%s)"
                } > "$TMP" 2>/dev/null && mv "$TMP" "$PEDIDOS/$USU.pedido" 2>/dev/null
                rm -f "$TMP" 2>/dev/null
            fi
            # Sem diretorio de pedidos (vigia nunca subiu), nao ha
            # o que fazer: sair em silencio, como hoje - mas NUNCA
            # tentar o poweroff cru, que so falharia mudo tambem.
            exit 0
            ;;
    esac
fi

passo "pedido recebido"
case "$ACAO" in
    desligar|reiniciar|sair)
        touch "/tmp/propria-sessao-fim-$(id -u)" 2>/dev/null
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
        if [ "$(id -u)" = "0" ]; then
            # Sessao local (console): o X e o Xorg desta maquina,
            # como sempre foi.
            killall Xorg 2>/dev/null
            killall X 2>/dev/null
        else
            # Sessao remota (xrdp/Xvnc): nao ha Xorg/X. O X da
            # sessao e o Xvnc DESTE usuario - killall como
            # usuario comum so alcanca os processos do proprio
            # uid, entao isto nao toca a sessao de ninguem mais.
            killall Xvnc 2>/dev/null
        fi
        killall icewm 2>/dev/null
        killall pcmanfm 2>/dev/null
        if [ "$(id -u)" != "0" ]; then
            # Por ultimo, o laco do sessao-remota.sh DESTA sessao:
            # sem mata-lo, ele relancaria o desktop em 2 s sobre
            # um X morto (ou vivo). A marca por usuario e o freio
            # de seguranca: o sessao-remota.sh corrigido confere
            # a marca antes de relancar e encerra o startwm,
            # devolvendo o usuario a tela de login do xrdp.
            touch "/tmp/propria-sessao-fim-$(id -u)" 2>/dev/null
            MEU_UID=$(id -u)
            for P in $(pgrep -u "$MEU_UID" -f sessao-remota.sh 2>/dev/null); do
                [ "$P" != "$$" ] && kill "$P" 2>/dev/null
            done
        fi
        ;;
esac
