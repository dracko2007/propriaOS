#!/bin/bash
# vm118.sh - variante do vm.sh do rig para o aceite da build118:
# mesma disciplina (UMA VM por vez, sockets em run/, disco qcow2 em
# discos/), mas a VGA sai com a resolucao preferida 1366x768
# (xres/yres) - a resolucao do aceite da SPEC-janelas (a tela do
# notebook do dono). Uso identico ao vm.sh:
#   vm118.sh start <nome> [iso] [mem_mb] [disco_gb]
#   vm118.sh stop  <nome>
#   vm118.sh status
set -u
BASE="$HOME/propria-aceite"
RUN="$BASE/run"; DISCOS="$BASE/discos"; LOGS="$BASE/logs"
SCRIPTS="$BASE/scripts"
ACAO="${1:-}"; NOME="${2:-}"

pid_vivo() { [ -f "$RUN/$1.pid" ] && kill -0 "$(cat "$RUN/$1.pid")" 2>/dev/null; }

alguma_vm_viva() {
    for p in "$RUN"/*.pid; do
        [ -e "$p" ] || continue
        local n; n=$(basename "$p" .pid)
        if pid_vivo "$n"; then echo "$n"; return 0; fi
    done
    return 1
}

case "$ACAO" in
start)
    [ -n "$NOME" ] || { echo "uso: vm118.sh start <nome> [iso] [mem_mb] [disco_gb]"; exit 2; }
    if VIVA=$(alguma_vm_viva); then
        echo "ERRO: ja ha uma VM rodando ($VIVA). Uma por vez."; exit 1
    fi
    ISO="${3:-}"
    MEM="${4:-4096}"
    TAM="${5:-16}"
    if [ "$MEM" -gt 4096 ]; then echo "ERRO: teto do rig = 4096 MB de RAM."; exit 1; fi
    DISCO="$DISCOS/$NOME.qcow2"
    if [ ! -f "$DISCO" ]; then
        qemu-img create -f qcow2 "$DISCO" "${TAM}G" >/dev/null || exit 1
        echo "disco criado: $DISCO (${TAM}G virtual)"
    fi
    # build118: disco B opcional (6o arg = GB) - alvo da SEGUNDA
    # instalacao (prova do progresso do instalador com a v17 ativa)
    DISCO2=""
    if [ -n "${6:-}" ]; then
        DISCO2="$DISCOS/$NOME-b.qcow2"
        if [ ! -f "$DISCO2" ]; then
            qemu-img create -f qcow2 "$DISCO2" "${6}G" >/dev/null || exit 1
            echo "disco B criado: $DISCO2 (${6}G virtual)"
        fi
    fi
    rm -f "$RUN/$NOME"-*.sock
    CMD=(qemu-system-x86_64
        -accel kvm -cpu host -smp 2 -m "$MEM"
        -display none
        -device virtio-vga,xres=1366,yres=768
        -usb -device usb-tablet
        -serial  "unix:$RUN/$NOME-ser.sock,server,nowait"
        -monitor "unix:$RUN/$NOME-mon.sock,server,nowait"
        -qmp     "unix:$RUN/$NOME-qmp.sock,server,nowait"
        -no-reboot
        -netdev user,id=net0,hostfwd=tcp::2222-:22 -device e1000,netdev=net0
        -drive "file=$DISCO,format=qcow2,if=ide,index=0"
        -pidfile "$RUN/$NOME.pid" -daemonize)
    if [ -n "$DISCO2" ]; then
        CMD+=(-drive "file=$DISCO2,format=qcow2,if=ide,index=1")
    fi
    if [ -n "$ISO" ]; then
        CMD+=(-cdrom "$ISO" -boot order=d)
    else
        CMD+=(-boot order=c)
    fi
    date +%s > "$RUN/$NOME.inicio"
    "${CMD[@]}" 2>>"$LOGS/qemu-$NOME.log"
    sleep 1
    if pid_vivo "$NOME"; then
        echo "VM $NOME no ar (pid $(cat "$RUN/$NOME.pid"), ${MEM} MB, KVM, 1366x768)"
    else
        echo "ERRO: QEMU nao subiu; veja $LOGS/qemu-$NOME.log"; exit 1
    fi
    ;;
stop)
    [ -n "$NOME" ] || { echo "uso: vm118.sh stop <nome>"; exit 2; }
    if pid_vivo "$NOME"; then
        python3 "$SCRIPTS/qmp.py" "$NOME" quit || kill "$(cat "$RUN/$NOME.pid")"
        sleep 1
        pid_vivo "$NOME" && kill "$(cat "$RUN/$NOME.pid")"
        echo "VM $NOME desligada."
    else
        echo "VM $NOME nao estava rodando."
    fi
    rm -f "$RUN/$NOME.pid" "$RUN/$NOME"-*.sock "$RUN/$NOME.inicio"
    ;;
status)
    if VIVA=$(alguma_vm_viva); then
        echo "rodando: $VIVA (pid $(cat "$RUN/$VIVA.pid"))"
    else
        echo "nenhuma VM rodando."
    fi
    ;;
*)
    echo "uso: vm118.sh start|stop|status ..."; exit 2;;
esac
