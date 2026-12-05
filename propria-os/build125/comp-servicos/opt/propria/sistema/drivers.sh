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

# build124 (rodada do dono, fotos do hardware real): a deteccao
# de som MENTIA. O 'estado' dizia audio_placa=sim com QUALQUER
# placa (inclusive so a HDMI) e as Configuracoes imprimiam
# FUNCIONANDO quando o amixer apenas EXISTIA - enquanto a
# bandeja, que chama 'amixer get Master' na placa padrao (a 0 =
# HDMI na maquina dele, sem controle Master e sem alto-falante),
# dizia "Sem placa de som". A verdade agora sai do
# /proc/asound/pcm: so e som de verdade um dispositivo de
# REPRODUCAO ANALOGICO (playback que nao seja HDMI).
# Os caminhos sao variaveis de ambiente so para o aceite poder
# testar a leitura com fixtures; em producao valem os /proc.
ASOUND_PCM=${PROPRIA_ASOUND_PCM:-/proc/asound/pcm}
ASOUND_CARDS=${PROPRIA_ASOUND_CARDS:-/proc/asound/cards}

# detectar_audio: imprime "tipo|carta|nome" -
#   tipo: analogico | hdmi | nenhum
#   carta: indice da primeira placa com playback analogico
#          (-1 quando nao ha; com hdmi, o indice da 1a placa)
#   nome: o nome dessa placa no /proc/asound/cards.
detectar_audio() {
  DA_TIPO=nenhum; DA_CARTA=-1; DA_NOME=""
  if [ -f "$ASOUND_PCM" ]; then
    DA_RES=$(awk -F: '
      {
        carta = substr($1, 1, 2) + 0
        nome = $2
        gsub(/^ +| +$/, "", nome)
        pb = ($4 ~ /playback [1-9]/) ? 1 : 0
        hdmi = (tolower(nome) ~ /hdmi/) ? 1 : 0
        if (pb && !hdmi && !achou_analog) { achou_analog = 1; a_carta = carta }
        if (pb && hdmi) { tem_hdmi = 1 }
        if (pb && !primeiro) { primeiro = 1; p_carta = carta }
      }
      END {
        if (achou_analog) print "analogico " a_carta
        else if (tem_hdmi) print "hdmi " p_carta
        else print "nenhum -1"
      }' "$ASOUND_PCM" 2>/dev/null)
    DA_TIPO=$(echo "$DA_RES" | cut -d' ' -f1)
    DA_CARTA=$(echo "$DA_RES" | cut -d' ' -f2)
    [ -n "$DA_TIPO" ] || { DA_TIPO=nenhum; DA_CARTA=-1; }
  fi
  if [ -f "$ASOUND_CARDS" ]; then
    DA_ALVO=$DA_CARTA; [ "$DA_ALVO" = "-1" ] && DA_ALVO=0
    DA_NOME=$(awk -v c="$DA_ALVO" '
      $1 == c && $2 ~ /^\[/ { sub(/^[^:]*: /, ""); print; exit }' "$ASOUND_CARDS" 2>/dev/null)
    if [ -z "$DA_NOME" ]; then
      DA_NOME=$(sed -n 's/^.*\]: //p' "$ASOUND_CARDS" 2>/dev/null | head -1)
    fi
  fi
  echo "$DA_TIPO|$DA_CARTA|$DA_NOME"
}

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
      mkdir -p /run/dbus /var/lib/bluetooth
      if [ ! -S /run/dbus/system_bus_socket ]; then
        dbus-daemon --system --fork 2>/dev/null
      fi
      # build124: espera o socket do bus existir (ate ~3 s)
      # antes de largar o bluetoothd - sem o bus ele morre na
      # largada, e a saida dele ia para /dev/null: o "instalou,
      # mas nao subiu" do dono nao deixava rastro nenhum.
      BTENT=0
      while [ ! -S /run/dbus/system_bus_socket ] && [ "$BTENT" -lt 3 ]; do
        sleep 1
        BTENT=$((BTENT + 1))
      done
      # o adaptador USB (btusb + firmware intel/ibt-*, que a
      # imagem traz) precisa do modulo carregado para o
      # bluetoothd enxergar o hardware.
      modprobe btusb 2>/dev/null
      # A saida vai para um log proprio: se ele morrer, o
      # motivo fica legivel em drivers-bt.log (e a ultima linha
      # entra no motivo do status).
      : >> "$SIS/drivers-bt.log"
      echo "=== bluetoothd $(date) ===" >> "$SIS/drivers-bt.log"
      # build124 (aceite): o daemon NAO esta no PATH - no
      # Alpine ele mora em /usr/lib/bluetooth/bluetoothd.
      # Chamar "bluetoothd" puro era o "instalou, mas nao
      # subiu" do dono: o shell respondia "not found".
      BT_DAEMON=""
      for cand in /usr/lib/bluetooth/bluetoothd /usr/libexec/bluetooth/bluetoothd; do
        if [ -x "$cand" ]; then BT_DAEMON="$cand"; break; fi
      done
      if [ -z "$BT_DAEMON" ] && command -v bluetoothd >/dev/null 2>&1; then
        BT_DAEMON=bluetoothd
      fi
      if [ -n "$BT_DAEMON" ]; then
        "$BT_DAEMON" >> "$SIS/drivers-bt.log" 2>&1 &
      else
        echo "bluetoothd: binario nao encontrado no sistema" >> "$SIS/drivers-bt.log"
      fi
      echo "drivers: bluetoothd iniciado (log: drivers-bt.log)"
    fi
  fi
  acertar_som
}

# build124: o acerto do som de verdade (ver o comentario da
# detectar_audio). Tres coisas, nesta ordem:
#   1) modulos de codec - em algumas maquinas o controlador
#      HDA sobe mas o codec analogico nao carrega sozinho;
#      tentar carregar e inofensivo quando ja esta no ar;
#   2) permissoes dos nos /dev/snd - eles nascem root:audio
#      0660 e NENHUM usuario humano esta no grupo audio: a
#      sessao (bandeja, apps, SSH) nao enxerga a placa e o
#      amixer responde como se nao houvesse placa. A raiz e
#      RAM, entao abrir os nos a cada boot nao persiste;
#   3) placa padrao do ALSA = a ANALOGICA (na maquina do dono
#      a placa 0 e a HDMI): /etc/asound.conf (raiz RAM,
#      regravado a cada boot) faz amixer sem -c, as teclas FN
#      do IceWM e os apps falarem com os alto-falantes.
acertar_som() {
  for m in snd_hda_codec_realtek snd_hda_codec_generic snd_hda_codec_hdmi; do
    modprobe "$m" 2>/dev/null
  done
  chmod 0666 /dev/snd/controlC* /dev/snd/pcmC* /dev/snd/hwC* /dev/snd/timer 2>/dev/null
  DA=$(detectar_audio)
  DA_TIPO=$(echo "$DA" | cut -d'|' -f1)
  DA_CARTA=$(echo "$DA" | cut -d'|' -f2)
  if [ "$DA_TIPO" = "analogico" ] && [ "$DA_CARTA" != "-1" ]; then
    {
      echo "# propria drivers (build124): placa padrao = analogica"
      echo "defaults.pcm.card $DA_CARTA"
      echo "defaults.ctl.card $DA_CARTA"
    } > /etc/asound.conf
    if command -v amixer >/dev/null 2>&1; then
      amixer -c "$DA_CARTA" -q sset Master unmute 2>/dev/null
      amixer -c "$DA_CARTA" -q sset Master 70% 2>/dev/null
      echo "drivers: som na placa analogica $DA_CARTA (padrao ALSA, Master 70%)"
    fi
  else
    # Sem analogica: um asound.conf NOSSO de um boot anterior
    # nao pode ficar apontando para uma placa que sumiu.
    if [ -f /etc/asound.conf ] && grep -q "propria drivers" /etc/asound.conf 2>/dev/null; then
      rm -f /etc/asound.conf
    fi
    echo "drivers: sem placa analogica (tipo=$DA_TIPO) - asound.conf nao gravado"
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
        # build124: se o bluetoothd morreu, a ultima linha do
        # log dele entra no motivo (sem '=' nem ';', que
        # quebrariam o chave=valor que as Configuracoes leem).
        if [ "$V_BT" != "sim" ] && [ -s "$SIS/drivers-bt.log" ]; then
          BTMSG=$(tail -1 "$SIS/drivers-bt.log" 2>/dev/null | tr '=;' '  ' | cut -c1-70)
          [ -n "$BTMSG" ] && V_MOTIVO="$V_MOTIVO (bluetooth: $BTMSG)"
        fi
      fi
      # build124: a verdade do som no status (analogico/hdmi/
      # nenhum) - as Configuracoes usam para nao prometer som
      # funcionando quando so ha a saida HDMI.
      DA=$(detectar_audio)
      V_AUDIO=$(echo "$DA" | cut -d'|' -f1)
      {
        echo "resultado=$V_RES"
        echo "pacotes=$V_PAC"
        echo "amixer=$V_AMIX"
        echo "acpid=$V_ACPI"
        echo "bluetoothd=$V_BT"
        echo "audio=$V_AUDIO"
        echo "motivo=$V_MOTIVO"
      } > "$STATUS"
      echo "drivers: habilitados (marca gravada) - resultado=$V_RES $V_MOTIVO"
    else
      MOTIVO=$(tail -1 "$SIS/drivers-apk.log" 2>/dev/null | tr '=' ' ' | cut -c1-90)
      DA=$(detectar_audio)
      {
        echo "resultado=erro"
        echo "pacotes=nao"
        echo "amixer=nao"
        echo "acpid=nao"
        echo "bluetoothd=nao"
        echo "audio=$(echo "$DA" | cut -d'|' -f1)"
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
    # build124: audio_tipo=analogico|hdmi|nenhum e
    # audio_carta=<indice da analogica ou -1> - a verdade do
    # /proc/asound/pcm (ver detectar_audio). audio_nome passa
    # a ser o da placa RELEVANTE (a analogica, quando existe),
    # nao mais o da primeira placa (que era a HDMI).
    DA=$(detectar_audio)
    echo "audio_tipo=$(echo "$DA" | cut -d'|' -f1)"
    echo "audio_carta=$(echo "$DA" | cut -d'|' -f2)"
    if ls -d /proc/asound/card[0-9]* >/dev/null 2>&1; then
      echo "audio_placa=sim"
      echo "audio_nome=$(echo "$DA" | cut -d'|' -f3)"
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
