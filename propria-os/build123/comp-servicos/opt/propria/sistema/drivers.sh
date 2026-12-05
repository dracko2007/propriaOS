#!/bin/sh
# drivers.sh - Propria OS (build119): pacotes de hardware que a
# imagem base NAO traz (ferramentas ALSA, Bluetooth, acpid),
# pedidos pelo dono na secao Drivers das Configuracoes - o som
# (HDA Intel) e o Bluetooth do notebook dele nao funcionavam
# porque faltavam as ferramentas e os servicos, nao o kernel.
#
# Desenho (o mesmo da edicao Server, Etapa 8): a raiz e RAM
# (diskless) - nada instalado por apk sobrevive ao boot. Os
# .apk do fechamento viajam DENTRO do componente, em
# /opt/propria/pacotes-drivers/, e sao instalados UMA VEZ POR
# BOOT com a guarda 'apk info -e', SEM rede (arquivos locais).
#
# Uso:
#   drivers.sh instalar  - instala agora, sobe os servicos e
#                          grava a marca de habilitado (a secao
#                          Drivers chama; o proximo boot repete
#                          sozinho via 'boot').
#   drivers.sh boot      - chamado do fim do 40-midia.start:
#                          SO age se a marca existir (quem
#                          nunca habilitou nao paga o custo).
#   drivers.sh estado    - imprime chave=valor do hardware e
#                          das ferramentas (diagnostico/testes).
#   drivers.sh dispositivos - lista o hardware PCI/USB do
#                          sysfs (classe traduzida, ids e o
#                          modulo driver de cada um, ou "-"):
#                          o embriao do gerenciador de
#                          dispositivos da secao Drivers.
#                          Impressoras (CUPS) ficam para a
#                          proxima rodada - o caminho esta
#                          preparado: mais um pacote no
#                          fechamento + um servico no
#                          subir_servicos, sem mudar o desenho.
#
# A marca: dados/.config/drivers-habilitados.
# O resultado da instalacao: dados/.sistema/drivers-status.txt
# (a secao Drivers le para mostrar o desfecho).
DADOS=/opt/propria/dados
SIS=$DADOS/.sistema
MARCA=$DADOS/.config/drivers-habilitados
STATUS=$SIS/drivers-status.txt
PACOTES=/opt/propria/pacotes-drivers
SISDRV=/opt/propria/sistema
mkdir -p "$SIS"

instalar_pacotes() {
  if apk info -e alsa-utils >/dev/null 2>&1 && apk info -e acpid >/dev/null 2>&1 && apk info -e bluez >/dev/null 2>&1; then
    echo "drivers: pacotes ja instalados neste boot"
    return 0
  fi
  echo "drivers: instalando pacotes do componente (sem rede)..."
  # build122: a saida do apk vai para um log proprio - se a
  # instalacao falhar, a ultima linha vira o "motivo" que a
  # secao Drivers mostra ao dono (resultado objetivo).
  apk add --allow-untrusted --force-non-repository "$PACOTES"/*.apk >> "$SIS/drivers-apk.log" 2>&1
}

subir_servicos() {
  # acpid: copia os modelos de evento (a raiz e RAM) e sobe o
  # daemon, que e quem entrega tampa/botao ao acpi-handler.sh.
  if [ -x /usr/sbin/acpid ]; then
    mkdir -p /etc/acpi/events
    cp "$SISDRV"/acpi/events/* /etc/acpi/events/ 2>/dev/null
    if ! pidof acpid >/dev/null 2>&1; then
      /usr/sbin/acpid 2>/dev/null
      echo "drivers: acpid no ar"
    fi
  fi
  # bluetoothd: precisa do dbus do sistema; a sessao sobe um
  # dbus de sessao, mas o bluetoothd quer o bus do SISTEMA.
  if [ -x /usr/lib/bluetooth/bluetoothd ] || [ -x /usr/sbin/bluetoothd ]; then
    if ! pidof bluetoothd >/dev/null 2>&1; then
      mkdir -p /run/dbus
      if [ ! -S /run/dbus/system_bus_socket ]; then
        dbus-daemon --system --fork 2>/dev/null
      fi
      bluetoothd >/dev/null 2>&1 &
      echo "drivers: bluetoothd iniciado"
    fi
  fi
  # ALSA: inicializa os controles da placa (desmuta o Master
  # quando ha amixer - a bandeja e o som passam a responder).
  if command -v amixer >/dev/null 2>&1; then
    amixer -q sset Master unmute 2>/dev/null
    amixer -q sset Master 70% 2>/dev/null
    echo "drivers: ALSA inicializado (Master desmutado em 70%)"
  fi
}

case "${1:-}" in
  instalar)
    exec >> "$SIS/drivers.log" 2>&1
    echo "=== drivers instalar $(date) ==="
    if instalar_pacotes; then
      subir_servicos
      mkdir -p "$DADOS/.config"
      touch "$MARCA"
      # build122 (item 3 - "instalei ou nao?"): o STATUS nao e
      # mais um "OK" seco - depois de subir os servicos, o
      # script VERIFICA item por item o que ficou de pe e
      # grava o resultado DETALHADO (chave=valor) que a secao
      # Drivers traduz para o dono: instalado e carregado /
      # parcial (o que faltou) / falhou (e o motivo).
      # A espera tem TENTATIVAS (ate ~8 s): o bluetoothd pode
      # demorar alguns segundos para daemonizar (espera o
      # dbus) - com uma espera seca de 1 s o aceite da build122
      # o declarou "nao subiu" estando ele de pe segundos
      # depois (falso negativo provado com pidof no guest).
      V_PAC=nao; V_AMIX=nao; V_ACPI=nao; V_BT=nao
      apk info -e alsa-utils >/dev/null 2>&1 && apk info -e acpid >/dev/null 2>&1 && apk info -e bluez >/dev/null 2>&1 && V_PAC=sim
      command -v amixer >/dev/null 2>&1 && V_AMIX=sim
      TENT=0
      while [ "$TENT" -lt 8 ]; do
        pidof acpid >/dev/null 2>&1 && V_ACPI=sim
        pidof bluetoothd >/dev/null 2>&1 && V_BT=sim
        [ "$V_ACPI" = "sim" ] && [ "$V_BT" = "sim" ] && break
        TENT=$((TENT + 1))
        sleep 1
      done
      V_RES=ok; V_MOTIVO=""
      if [ "$V_PAC" != "sim" ]; then
        V_RES=parcial; V_MOTIVO="pacotes nao conferem instalados"
      fi
      if [ "$V_AMIX" != "sim" ] || [ "$V_ACPI" != "sim" ] || [ "$V_BT" != "sim" ]; then
        V_RES=parcial
        FALTAM=""
        [ "$V_AMIX" != "sim" ] && FALTAM="$FALTAM amixer"
        [ "$V_ACPI" != "sim" ] && FALTAM="$FALTAM acpid"
        [ "$V_BT" != "sim" ] && FALTAM="$FALTAM bluetoothd"
        V_MOTIVO="nao subiu:$FALTAM"
      fi
      {
        echo "resultado=$V_RES"
        echo "pacotes=$V_PAC"
        echo "amixer=$V_AMIX"
        echo "acpid=$V_ACPI"
        echo "bluetoothd=$V_BT"
        echo "motivo=$V_MOTIVO"
      } > "$STATUS"
      echo "drivers: habilitados (marca gravada) - resultado=$V_RES $V_MOTIVO"
    else
      MOTIVO=$(tail -1 "$SIS/drivers-apk.log" 2>/dev/null | tr '=' ' ' | cut -c1-90)
      {
        echo "resultado=erro"
        echo "pacotes=nao"
        echo "amixer=nao"
        echo "acpid=nao"
        echo "bluetoothd=nao"
        echo "motivo=falha no apk: $MOTIVO"
      } > "$STATUS"
      echo "drivers: ERRO na instalacao dos pacotes ($MOTIVO)"
      exit 1
    fi
    ;;
  boot)
    [ -f "$MARCA" ] || exit 0
    exec >> "$SIS/drivers.log" 2>&1
    echo "=== drivers boot $(date) ==="
    instalar_pacotes && subir_servicos
    ;;
  estado)
    # Contrato com a secao Drivers das Configuracoes:
    # audio_placa=sim|nao, audio_nome=<nome curto da placa>,
    # audio_kernel=<n de modulos snd>, amixer/acpid/
    # bt_hardware/bt_servico/habilitados=sim|nao.
    if ls -d /proc/asound/card[0-9]* >/dev/null 2>&1; then
      echo "audio_placa=sim"
      echo "audio_nome=$(sed -n 's/^.*\]: //p' /proc/asound/cards 2>/dev/null | head -1)"
    else
      echo "audio_placa=nao"
      echo "audio_nome="
    fi
    echo "audio_kernel=$(grep -c '^snd' /proc/modules 2>/dev/null || echo 0)"
    command -v amixer >/dev/null 2>&1 && echo "amixer=sim" || echo "amixer=nao"
    pidof acpid >/dev/null 2>&1 && echo "acpid=sim" || echo "acpid=nao"
    [ -d /sys/class/bluetooth ] && [ -n "$(ls /sys/class/bluetooth 2>/dev/null)" ] && echo "bt_hardware=sim" || echo "bt_hardware=nao"
    pidof bluetoothd >/dev/null 2>&1 && echo "bt_servico=sim" || echo "bt_servico=nao"
    [ -f "$MARCA" ] && echo "habilitados=sim" || echo "habilitados=nao"
    ;;
  dispositivos)
    # PCI/USB pelo sysfs - sem lspci/lsusb (a imagem nao os
    # traz). Formato: TIPO|nome|vendor:device|driver|-.
    classe_nome() {
      case "$1" in
        00) echo "Placa de vídeo (VGA)" ;;
        02) echo "Placa de vídeo 3D" ;;
        *) echo "Vídeo" ;;
      esac
    }
    for d in /sys/bus/pci/devices/*; do
      [ -d "$d" ] || continue
      CLS=$(cat "$d/class" 2>/dev/null)
      BASE=$(echo "$CLS" | cut -c3-4)
      SUB=$(echo "$CLS" | cut -c5-6)
      case "$BASE" in
        01) NOME="Armazenamento"; [ "$SUB" = "08" ] && NOME="Armazenamento NVMe"; [ "$SUB" = "06" ] && NOME="Armazenamento SATA" ;;
        02) NOME="Rede"; [ "$SUB" = "00" ] && NOME="Rede Ethernet" ;;
        03) NOME=$(classe_nome "$SUB") ;;
        04) NOME="Multimídia"; [ "$SUB" = "03" ] && NOME="Áudio HD"; [ "$SUB" = "01" ] && NOME="Áudio" ;;
        05) NOME="Memória" ;;
        06) NOME="Ponte" ;;
        07) NOME="Comunicação" ;;
        08) NOME="Sistema" ;;
        09) NOME="Entrada" ;;
        0a) NOME="Encaixe" ;;
        0b) NOME="Processador" ;;
        0c) NOME="Barramento serial"; [ "$SUB" = "03" ] && NOME="Controladora USB" ;;
        0d) NOME="Sem fio" ;;
        0e) NOME="Inteligente" ;;
        0f) NOME="Criptografia" ;;
        *) NOME="Dispositivo PCI (classe $BASE)" ;;
      esac
      DRV="-"
      [ -L "$d/driver" ] && DRV=$(basename "$(readlink "$d/driver" 2>/dev/null)" 2>/dev/null)
      echo "PCI|$NOME|$(cat "$d/vendor" 2>/dev/null):$(cat "$d/device" 2>/dev/null)|$DRV"
    done
    for d in /sys/bus/usb/devices/*; do
      [ -f "$d/idVendor" ] || continue
      PROD=$(cat "$d/product" 2>/dev/null)
      [ -n "$PROD" ] || PROD="Dispositivo USB"
      DRV="-"
      [ -L "$d/driver" ] && DRV=$(basename "$(readlink "$d/driver" 2>/dev/null)" 2>/dev/null)
      echo "USB|$PROD|$(cat "$d/idVendor" 2>/dev/null):$(cat "$d/idProduct" 2>/dev/null)|$DRV"
    done
    ;;
  *)
    echo "uso: drivers.sh instalar|boot|estado|dispositivos" >&2
    exit 2
    ;;
esac
