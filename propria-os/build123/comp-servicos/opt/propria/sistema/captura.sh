#!/bin/sh
# captura.sh - Propria OS (build120): o lado sistema da
# ferramenta de captura de tela (apps/captura.propria).
#
# A FOTO (area e tela cheia) e feita pelo captura.py (ctypes/
# libX11) e NAO precisa de pacote nenhum. O VIDEO usa o ffmpeg
# (x11grab), que e pesado demais para a imagem base: o fechamento
# de pacotes viaja no componente servicos (pacotes-captura/) e e
# instalado SOB DEMANDA, no mesmo padrao da secao Drivers da
# build119: marca em dados/.config, reinstalacao a cada boot se
# a marca existir, status em arquivo para o app acompanhar.
#
#   captura.sh estado            ffmpeg=.. gravando=.. habilitada=..
#   captura.sh habilitar         instala o ffmpeg agora (fundo)
#   captura.sh boot              no boot: reinstala se marcado
#   captura.sh gravar-iniciar <saida.mkv>
#   captura.sh gravar-parar      para (SIGINT: o ffmpeg fecha o
#                                arquivo direito) e espera
#
# DISPLAY: quem chama (o app, na sessao grafica) ja tem o
# DISPLAY certo - console :0 ou a sessao do terminal. O ffmpeg
# herda o ambiente de quem o lancou.
DADOS=/opt/propria/dados
SIS=/opt/propria/sistema
MARCA="$DADOS/.config/captura-habilitada"
STATUS="$DADOS/.sistema/captura-status.txt"
LOG="$DADOS/.sistema/captura.log"
PIDARQ="$DADOS/.sistema/captura.pid"
PACOTES=/opt/propria/pacotes-captura

log() { echo "$(date '+%H:%M:%S') captura: $*" >> "$LOG" 2>/dev/null; }

tem_ffmpeg() { [ -x /usr/bin/ffmpeg ]; }

gravando() { [ -f "$PIDARQ" ] && kill -0 "$(cat "$PIDARQ" 2>/dev/null)" 2>/dev/null; }

instalar_ffmpeg() {
    mkdir -p "$DADOS/.sistema" "$DADOS/.config"
    echo "instalando" > "$STATUS"
    log "instalando o conjunto de captura (ffmpeg) de $PACOTES"
    if apk add --allow-untrusted --force-non-repository \
            "$PACOTES"/*.apk >> "$LOG" 2>&1; then
        touch "$MARCA"
        echo "ok" > "$STATUS"
        log "ffmpeg instalado; gravacao de tela habilitada"
        return 0
    fi
    echo "erro" > "$STATUS"
    log "FALHOU a instalacao do ffmpeg (ver o log acima)"
    return 1
}

case "${1:-}" in
estado)
    printf 'ffmpeg=%s gravando=%s habilitada=%s\n' \
        "$(tem_ffmpeg && echo sim || echo nao)" \
        "$(gravando && echo sim || echo nao)" \
        "$([ -f "$MARCA" ] && echo sim || echo nao)"
    ;;
habilitar)
    if tem_ffmpeg; then
        touch "$MARCA" 2>/dev/null
        echo "ok" > "$STATUS" 2>/dev/null
        echo "ffmpeg ja presente"
        exit 0
    fi
    # O app acompanha pelo arquivo de status; instala em fundo
    # para a chamada voltar na hora (padrao da secao Drivers).
    nohup /bin/sh "$SIS/captura.sh" instalar-agora >/dev/null 2>&1 &
    echo "instalando"
    ;;
instalar-agora)
    instalar_ffmpeg
    ;;
boot)
    # Chamado do 40-midia.start. Sem a marca, sai em silencio.
    [ -f "$MARCA" ] || exit 0
    if ! tem_ffmpeg; then
        instalar_ffmpeg
    fi
    ;;
gravar-iniciar)
    SAIDA="${2:-}"
    [ -n "$SAIDA" ] || { echo "uso: captura.sh gravar-iniciar <saida>" >&2; exit 2; }
    tem_ffmpeg || { echo "sem ffmpeg - habilite a gravacao primeiro" >&2; exit 1; }
    if gravando; then echo "ja esta gravando" >&2; exit 1; fi
    # Tamanho da tela: pergunta ao captura.py seria exagero;
    # o x11grab aceita -video_size a partir do xrandr quando
    # existe, senao usa o tamanho do display via ffmpeg mesmo
    # (sem -video_size ele pega a tela inteira do DISPLAY).
    mkdir -p "$(dirname "$SAIDA")"
    CODIFICADOR=libx264
    ffmpeg -hide_banner -encoders 2>/dev/null | grep -q ' libx264 ' || CODIFICADOR=mpeg4
    nohup ffmpeg -y -f x11grab -framerate 25 -i "${DISPLAY:-:0}.0" \
        -c:v "$CODIFICADOR" -preset veryfast -pix_fmt yuv420p \
        "$SAIDA" >> "$LOG" 2>&1 &
    echo $! > "$PIDARQ"
    log "gravacao iniciada: $SAIDA (codificador $CODIFICADOR, DISPLAY=${DISPLAY:-:0})"
    echo "gravando: $SAIDA"
    ;;
gravar-parar)
    if gravando; then
        PID="$(cat "$PIDARQ")"
        kill -INT "$PID" 2>/dev/null
        # Espera o ffmpeg fechar o arquivo (teto de 15s).
        N=0
        while kill -0 "$PID" 2>/dev/null && [ "$N" -lt 30 ]; do
            sleep 0.5; N=$((N + 1))
        done
        kill -0 "$PID" 2>/dev/null && kill -9 "$PID" 2>/dev/null
        log "gravacao parada (pid $PID)"
    fi
    rm -f "$PIDARQ"
    echo "parado"
    ;;
*)
    echo "uso: captura.sh estado|habilitar|boot|gravar-iniciar <arq>|gravar-parar" >&2
    exit 2
    ;;
esac
