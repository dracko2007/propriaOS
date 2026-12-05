#!/bin/sh
# usuarios-acesso.sh - Propria OS (build120): complementos do
# app Usuarios Propria Terminal (apps/usuarios_terminal.propria)
# que o usuarios.py da shell nao cobre.
#
#   usuarios-acesso.sh senha <nome> <arq-senha>
#       Redefine a senha do usuario (chpasswd), sincroniza o
#       espelho dados/.config/usuarios.shadow (o 05-usuarios
#       recria os usuarios a cada boot A PARTIR dele - sem
#       sincronizar, a senha nova se perderia no reboot) e
#       atualiza o Samba se ele estiver instalado. O arquivo da
#       senha e apagado ao fim (o app o cria 0600 em
#       dados/.sistema/, padrao S2-TOCTOU da build116).
#       A troca de senha do File Browser/Nextcloud NAO e feita
#       aqui (ficam com a senha da criacao) - parcial declarado
#       nas notas da build120.
USUARIOS_PY=/opt/propria/sistema/usuarios.py
DADOS=/opt/propria/dados
EVENTOS="$DADOS/.sistema/eventos.log"

evento() {
    mkdir -p "$DADOS/.sistema" 2>/dev/null
    echo "$(date '+%Y-%m-%d %H:%M:%S') usuarios-acesso: $*" >> "$EVENTOS" 2>/dev/null
}

case "${1:-}" in
senha)
    NOME="${2:-}"; ARQ="${3:-}"
    [ -n "$NOME" ] && [ -f "$ARQ" ] || \
        { echo "uso: usuarios-acesso.sh senha <nome> <arq-senha>" >&2; exit 2; }
    grep -qx "$NOME" "$DADOS/.config/usuarios-lista.txt" 2>/dev/null || \
        { echo "usuario nao e do terminal: $NOME" >&2; rm -f "$ARQ"; exit 1; }
    SENHA=$(cat "$ARQ")
    rm -f "$ARQ"
    [ -n "$SENHA" ] || { echo "senha vazia" >&2; exit 1; }
    if ! printf '%s:%s\n' "$NOME" "$SENHA" | chpasswd 2>/dev/null; then
        echo "chpasswd falhou" >&2
        exit 1
    fi
    # Espelho do hash para o boot seguinte (mesma regra do
    # usuarios.py: copia a linha atual de /etc/shadow).
    LINHA=$(grep "^${NOME}:" /etc/shadow 2>/dev/null | head -1)
    ESPELHO="$DADOS/.config/usuarios.shadow"
    if [ -n "$LINHA" ]; then
        touch "$ESPELHO" 2>/dev/null; chmod 600 "$ESPELHO" 2>/dev/null
        grep -v "^${NOME}:" "$ESPELHO" > "$ESPELHO.tmp" 2>/dev/null
        echo "$LINHA" >> "$ESPELHO.tmp"
        mv "$ESPELHO.tmp" "$ESPELHO"; chmod 600 "$ESPELHO" 2>/dev/null
    fi
    if command -v smbpasswd >/dev/null 2>&1; then
        printf '%s\n%s\n' "$SENHA" "$SENHA" | smbpasswd -s -a "$NOME" >/dev/null 2>&1
    fi
    evento "senha redefinida pelo app: $NOME"
    echo "ok: senha de $NOME redefinida"
    ;;
*)
    echo "uso: usuarios-acesso.sh senha <nome> <arq-senha>" >&2
    exit 2
    ;;
esac
