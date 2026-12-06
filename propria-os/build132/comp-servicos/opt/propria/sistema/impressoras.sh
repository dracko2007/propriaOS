#!/bin/sh
# impressoras.sh - Propria OS (build120): o lado sistema da
# secao Impressoras das Configuracoes (apps 9.3.12).
#
# O CUPS NAO vai na imagem base: o fechamento (cups +
# cups-filters + ghostscript + poppler, ~42 MB) viaja no
# componente servicos (pacotes-impressoras/) e e instalado SOB
# DEMANDA, no padrao da secao Drivers (build119): marca em
# dados/.config, status em arquivo, reinstalacao a cada boot.
#
# A raiz e volatil (disco em RAM): as filas criadas vivem em
# /etc/cups/printers.conf, entao cada mudanca e espelhada em
# dados/.config/cups/ e restaurada no boot ANTES do cupsd
# subir - senao a impressora "some" a cada reinicio.
#
#   impressoras.sh estado      cups=.. cupsd=.. habilitadas=.. filas=N status=..
#   impressoras.sh instalar    instala em fundo (o app le o status)
#   impressoras.sh boot        boot: instala se marcado, restaura, sobe o cupsd
#   impressoras.sh detectar    linhas URI|rotulo (lpinfo -v)
#   impressoras.sh lista       linhas NOME|estado (lpstat -p)
#   impressoras.sh adicionar <nome> <uri> <raw|everywhere>
#   impressoras.sh teste <nome>  pagina de teste; espera e diz o fim
DADOS=/opt/propria/dados
SIS=/opt/propria/sistema
MARCA="$DADOS/.config/impressoras-habilitadas"
STATUS="$DADOS/.sistema/impressoras-status.txt"
LOG="$DADOS/.sistema/impressoras.log"
PACOTES=/opt/propria/pacotes-impressoras
PERSIST="$DADOS/.config/cups"

log() { echo "$(date '+%H:%M:%S') impressoras: $*" >> "$LOG" 2>/dev/null; }

tem_cups() { [ -x /usr/sbin/cupsd ]; }
cupsd_vivo() { pidof cupsd >/dev/null 2>&1; }

preparar_dirs() {
    mkdir -p /var/run/cups /var/spool/cups/tmp /var/cache/cups \
             /var/log/cups /etc/cups/ppd "$DADOS/impressoes" 2>/dev/null
    chmod 777 "$DADOS/impressoes" 2>/dev/null
}

salvar_filas() {
    mkdir -p "$PERSIST/ppd" 2>/dev/null
    [ -f /etc/cups/printers.conf ] && \
        cp /etc/cups/printers.conf "$PERSIST/printers.conf" 2>/dev/null
    rm -f "$PERSIST/ppd"/*.ppd 2>/dev/null
    cp /etc/cups/ppd/*.ppd "$PERSIST/ppd/" 2>/dev/null
    log "filas salvas em dados/.config/cups"
}

restaurar_filas() {
    [ -f "$PERSIST/printers.conf" ] || return 0
    mkdir -p /etc/cups/ppd 2>/dev/null
    cp "$PERSIST/printers.conf" /etc/cups/printers.conf 2>/dev/null
    cp "$PERSIST"/ppd/*.ppd /etc/cups/ppd/ 2>/dev/null
    log "filas restauradas de dados/.config/cups"
}

subir_cupsd() {
    tem_cups || return 1
    preparar_dirs
    if [ -f "$SIS/impressoras/cupsd.conf" ]; then
        cp "$SIS/impressoras/cupsd.conf" /etc/cups/cupsd.conf 2>/dev/null
    fi
    # (Historico do aceite build120: a fila de teste ja foi
    # file:/... - nao funciona: o pacote cups 2.4.18 do Alpine
    # NAO traz o backend "file", e a diretiva FileDevice mora
    # no cups-files.conf. A fila de teste virou socket:// para
    # um ouvinte local - ver o comando teste.)
    if ! cupsd_vivo; then
        /usr/sbin/cupsd 2>>"$LOG"
        # Espera o socket responder (teto ~10s).
        N=0
        while [ "$N" -lt 20 ]; do
            lpstat -r >/dev/null 2>&1 && break
            sleep 0.5; N=$((N + 1))
        done
        log "cupsd no ar (pidof: $(pidof cupsd 2>/dev/null))"
    fi
    return 0
}

instalar_cups() {
    mkdir -p "$DADOS/.sistema" "$DADOS/.config"
    echo "instalando" > "$STATUS"
    log "instalando o conjunto de impressoras (CUPS) de $PACOTES"
    if apk add --allow-untrusted --force-non-repository \
            "$PACOTES"/*.apk >> "$LOG" 2>&1; then
        touch "$MARCA"
        restaurar_filas
        if subir_cupsd; then
            echo "ok" > "$STATUS"
            log "CUPS instalado e rodando"
            return 0
        fi
        echo "erro" > "$STATUS"
        log "pacotes instalados, mas o cupsd nao subiu"
        return 1
    fi
    echo "erro" > "$STATUS"
    log "FALHOU a instalacao do CUPS (ver o log acima)"
    return 1
}

case "${1:-}" in
estado)
    NF=0
    [ -f /etc/cups/printers.conf ] && \
        NF=$(grep -c '^<Printer' /etc/cups/printers.conf 2>/dev/null)
    printf 'cups=%s cupsd=%s habilitadas=%s filas=%s status=%s\n' \
        "$(tem_cups && echo sim || echo nao)" \
        "$(cupsd_vivo && echo sim || echo nao)" \
        "$([ -f "$MARCA" ] && echo sim || echo nao)" \
        "${NF:-0}" \
        "$(cat "$STATUS" 2>/dev/null || echo -)"
    ;;
instalar)
    if tem_cups; then
        touch "$MARCA" 2>/dev/null
        restaurar_filas
        subir_cupsd
        echo "ok" > "$STATUS" 2>/dev/null
        echo "cups ja presente"
        exit 0
    fi
    nohup /bin/sh "$SIS/impressoras.sh" instalar-agora >/dev/null 2>&1 &
    echo "instalando"
    ;;
instalar-agora)
    instalar_cups
    ;;
boot)
    [ -f "$MARCA" ] || exit 0
    if ! tem_cups; then
        instalar_cups
    else
        restaurar_filas
        subir_cupsd
    fi
    ;;
detectar)
    tem_cups || { echo "-|CUPS nao instalado"; exit 0; }
    cupsd_vivo || subir_cupsd >/dev/null 2>&1
    lpinfo -v 2>/dev/null | while IFS= read -r L; do
        URI=$(echo "$L" | awk '{print $2}')
        case "$URI" in
        *://*) echo "$URI|$(echo "$L" | cut -d' ' -f1) $URI" ;;
        esac
    done
    ;;
lista)
    tem_cups || exit 0
    lpstat -p 2>/dev/null | grep '^printer' | while IFS= read -r L; do
        NOME=$(echo "$L" | awk '{print $2}')
        echo "$NOME|$L"
    done
    ;;
adicionar)
    NOME="${2:-}"; URI="${3:-}"; MODELO="${4:-everywhere}"
    [ -n "$NOME" ] && [ -n "$URI" ] || \
        { echo "uso: impressoras.sh adicionar <nome> <uri> <raw|everywhere>" >&2; exit 2; }
    tem_cups || { echo "CUPS nao instalado" >&2; exit 1; }
    cupsd_vivo || subir_cupsd >/dev/null 2>&1
    case "$MODELO" in
    raw) M="raw" ;;
    *)   M="everywhere" ;;
    esac
    mkdir -p "$DADOS/impressoes" 2>/dev/null; chmod 777 "$DADOS/impressoes" 2>/dev/null
    if lpadmin -p "$NOME" -E -v "$URI" -m "$M" 2>>"$LOG"; then
        salvar_filas
        log "fila criada: $NOME -> $URI (modelo $M)"
        echo "ok: $NOME"
    else
        log "lpadmin FALHOU para $NOME ($URI, $M)"
        echo "erro ao criar a fila (ver $LOG)" >&2
        exit 1
    fi
    ;;
teste)
    NOME="${2:-}"
    [ -n "$NOME" ] || { echo "uso: impressoras.sh teste <nome>" >&2; exit 2; }
    cupsd_vivo || subir_cupsd >/dev/null 2>&1
    # Fila de TESTE local: o destino e um ouvinte nc na 9101
    # (a "impressora de rede" simulada desta maquina) que salva
    # o que recebe em dados/impressoes/teste.ps. Sobe o ouvinte
    # antes de imprimir - ele sai sozinho ao fim da conexao.
    URI=$(lpstat -v "$NOME" 2>/dev/null | sed -n 's/^device for [^:]*: //p')
    if [ "$URI" = "socket://127.0.0.1:9101" ]; then
        rm -f "$DADOS/impressoes/teste.ps"
        # stdout do nc e SO o teste.ps: um ">>$LOG" depois do ">"
        # desvia a pagina para o log e o arquivo fica vazio
        # (bug pego na retomada do aceite build120).
        nc -l -p 9101 > "$DADOS/impressoes/teste.ps" < /dev/null 2>>"$LOG" &
        sleep 1
    fi
    # O lp responde "request id is <FILA>-<N> (1 file(s))" - a
    # primeira versao pescava o id com grep 'id ...' e capturava
    # a palavra "is", entao o teste SEMPRE dizia "pendente"
    # mesmo com a pagina entregue (aceite build120).
    JOB=$(lp -d "$NOME" /usr/share/cups/data/testprint 2>/dev/null | \
          sed -n 's/.*request id is \([^ ]*\).*/\1/p')
    [ -n "$JOB" ] || { echo "erro: lp nao aceitou o trabalho" >&2; exit 1; }
    log "pagina de teste enviada para $NOME (trabalho $JOB)"
    # Espera concluir (teto ~30s): some da lista de ativos e
    # aparece nos concluidos.
    EXTRA=""
    [ "$URI" = "socket://127.0.0.1:9101" ] && \
        EXTRA=" (pagina recebida em dados/impressoes/teste.ps)"
    N=0
    while [ "$N" -lt 30 ]; do
        if lpstat -W completed -o "$NOME" 2>/dev/null | grep -q "^$JOB"; then
            echo "concluido: $JOB$EXTRA"
            exit 0
        fi
        lpstat -o "$NOME" 2>/dev/null | grep -q "^$JOB" || {
            # Sumiu dos ativos: confere nos concluidos.
            if lpstat -W completed -o "$NOME" 2>/dev/null | grep -q "^$JOB"; then
                echo "concluido: $JOB$EXTRA"
                exit 0
            fi
        }
        sleep 1; N=$((N + 1))
    done
    echo "pendente: $JOB (ainda na fila apos 30s)"
    ;;
*)
    echo "uso: impressoras.sh estado|instalar|boot|detectar|lista|adicionar|teste" >&2
    exit 2
    ;;
esac
