#!/bin/sh
# Propria OS 9.1.1 - rede do aparelho (cabo ou Wi-Fi).
#
# Subcomandos:
#   aplicar            (boot, via 04-rede.start) se houver cabo com
#                      link+IP, fica no cabo; senao, se a particao de
#                      dados tiver .config/rede.conf com uma rede
#                      Wi-Fi escolhida na instalacao, conecta nela.
#   escanear           lista os SSIDs visiveis, um por linha (ou
#                      uma linha "WIFIERR:<motivo>")
#   conectar <arq>     conecta numa rede: <arq> temporario (0600)
#                      com linhas "ssid=" e "senha="; o arquivo e
#                      APAGADO apos a leitura. Imprime
#                      "WIFIOK:<ip>" ou "WIFIERR:<motivo>".
#   estado             imprime o estado atual: uma linha
#                      "tipo|ssid|detalhe" (tipo: cabo|wifi|semrede)
#
# A senha do Wi-Fi NUNCA aparece em log nem no estado: ela so
# existe no rede.conf (0600) da particao de dados e no
# wpa_supplicant.conf gerado EM RAM (/tmp) a cada conexao.
#
# O wpa_supplicant 2.10 do Alpine nao aceita a flag -f (log em
# arquivo): a saida dele e redirecionada para /tmp/rede.log.

CONF=/opt/propria/dados/.config/rede.conf
ESTADO=/opt/propria/rede-estado.tmp
WPACONF=/tmp/rede-wpa.conf
WPALOG=/tmp/rede.log

log() { echo "rede: $*"; }

# build107/M3b: alem dos nomes classicos (wlan*/eth*) que o
# Alpine+mdev gera, aceita os nomes PREVISIVEIS (wlp*/wlx*,
# enp*/ens*/eno*/enx*) - numa base com eudev/udev a placa pode
# nascer com esses nomes e o Wi-Fi/cabo "sumia" sem explicacao.
# A ordem preserva a preferencia historica: classico primeiro.
iface_wifi() {
  for padrao in wlan wlp wlx wl; do
    for i in /sys/class/net/$padrao*; do
      [ -e "$i" ] || continue
      basename "$i"
      return 0
    done
  done
  return 1
}

iface_cabo() {
  for padrao in eth enp ens eno enx en; do
    for i in /sys/class/net/$padrao*; do
      [ -e "$i" ] || continue
      basename "$i"
      return 0
    done
  done
  return 1
}

ip_de() { ip -4 addr show "$1" 2>/dev/null | sed -n 's/.*inet \([0-9.]*\)\/.*/\1/p' | head -1; }

# (build108/H: a antiga esc(), que escapava \ e " para o
# wpa_supplicant.conf, foi aposentada - o arquivo agora so
# recebe SSID/PSK em hexadecimal, sem aspas e sem escape.
# Ver conectar_wifi.)

grava_estado() { printf '%s|%s|%s\n' "$1" "$2" "$3" > "$ESTADO"; }

# conectar_wifi <ssid> <senha>: sobe o wpa_supplicant (conf em
# RAM), espera associar e pede IP por DHCP. Devolve 0 e imprime
# so o IP em stdout; o motivo da falha vai para o stderr.
conectar_wifi() {
  SSID="$1"; SENHA="$2"
  IFACE=$(iface_wifi) || { echo "sem interface Wi-Fi" >&2; return 1; }
  ip link set "$IFACE" up 2>/dev/null
  # wpa_supplicant anterior NESTA interface (ex.: o do
  # escaneamento): encerra so o dela, pelo socket de controle -
  # nunca derruba supplicant de outra interface.
  wpa_cli -i "$IFACE" terminate >/dev/null 2>&1
  sleep 1
  # build108/H (segunda revisao + adendo): o wpa_supplicant
  # .conf NAO recebe SSID/senha como texto entre aspas: aspas
  # ou QUEBRA DE LINHA no SSID/senha injetariam diretivas
  # arbitrarias no bloco network={} (escapar " e \ nao cobre
  # quebra de linha). Forma blindada:
  #   - ssid em HEX, sem aspas (formato nativo do
  #     wpa_supplicant: aceita qualquer byte, sem escape);
  #   - com senha, psk=<64 hex> PRE-CALCULADO: PBKDF2-HMAC-
  #     SHA1(senha, sal=SSID, 4096 iteracoes, 32 bytes) - o
  #     mesmo calculo do wpa_passphrase, feito aqui em
  #     Python com os valores pelo AMBIENTE (os.environb,
  #     byte a byte): nunca por argv, nunca interpolados
  #     em string de shell.
  # build109/H (+ adendo): o comprimento e validado AQUI,
  # no Python, sobre os BYTES da senha (ela chega como
  # bytes, via os.environb) - o limite WPA2 e de 8 a 63
  # BYTES, nao caracteres: uma senha de 55 caracteres
  # acentuados pode ter 70+ bytes e tem de ser recusada
  # (com len() de str ela passaria). Sem validacao, o
  # pbkdf2_hmac aceita qualquer tamanho calado e geraria
  # um psk= formalmente valido que NUNCA associa: o
  # usuario via so "nao associou", sem pista.
  # Protocolo de 3 linhas do Python: ssid-hex / MODO /
  # psk-hex, com MODO em {"", PBKDF2, BRUTO, INVALIDA}:
  #   - senha vazia (rede aberta): MODO vazio -> o bloco
  #     abaixo grava key_mgmt=NONE, sem psk= (caso a);
  #   - 8 a 63 bytes: PBKDF2-HMAC-SHA1 como acima;
  #   - 64 caracteres HEX: PSK BRUTO (decisao do dono,
  #     registrada nas NOTAS-109): e a chave crua na
  #     semantica nativa do wpa_supplicant - aceita e
  #     gravada DIRETO como psk=<hex>, SEM PBKDF2;
  #   - qualquer outra coisa fora da faixa: INVALIDA ->
  #     erro explicito ANTES de escrever o conf.
  DADOS_WPA=$(SSID="$SSID" SENHA="$SENHA" python3 -c '
import hashlib, os
ssid = os.environb[b"SSID"]
senha = os.environb.get(b"SENHA", b"")
print(ssid.hex())
if not senha:
    print("")
    print("")
elif len(senha) == 64 and all(c in b"0123456789abcdefABCDEF" for c in senha):
    print("BRUTO")
    print(senha.decode().lower())
elif len(senha) < 8 or len(senha) > 63:
    print("INVALIDA")
    print("")
else:
    print("PBKDF2")
    print(hashlib.pbkdf2_hmac("sha1", senha, ssid, 4096, 32).hex())
' 2>/dev/null)
  SSID_HEX=$(printf '%s\n' "$DADOS_WPA" | sed -n '1p')
  PSK_MODO=$(printf '%s\n' "$DADOS_WPA" | sed -n '2p')
  PSK_HEX=$(printf '%s\n' "$DADOS_WPA" | sed -n '3p')
  if [ -z "$SSID_HEX" ]; then
    echo "falha ao preparar o nome da rede" >&2
    return 1
  fi
  if [ "$PSK_MODO" = "INVALIDA" ]; then
    echo "senha fora do padrao WPA2 (use de 8 a 63 caracteres, ou a chave crua de 64 hex)" >&2
    return 1
  fi
  if [ -n "$SENHA" ] && [ -z "$PSK_HEX" ]; then
    echo "falha ao preparar a senha da rede" >&2
    return 1
  fi
  mkdir -p /var/run/wpa_supplicant
  {
    echo "ctrl_interface=/var/run/wpa_supplicant"
    echo "network={"
    printf '  ssid=%s\n' "$SSID_HEX"
    if [ -n "$SENHA" ]; then
      printf '  psk=%s\n' "$PSK_HEX"
    else
      echo "  key_mgmt=NONE"
    fi
    echo "}"
  } > "$WPACONF"
  chmod 600 "$WPACONF"
  wpa_supplicant -B -i "$IFACE" -c "$WPACONF" >>"$WPALOG" 2>&1
  n=0
  while [ $n -lt 20 ]; do
    st=$(wpa_cli -i "$IFACE" status 2>/dev/null | sed -n 's/^wpa_state=//p')
    [ "$st" = "COMPLETED" ] && break
    sleep 1; n=$((n + 1))
  done
  if [ "$st" != "COMPLETED" ]; then
    echo "nao associou (senha errada ou rede fora de alcance)" >&2
    return 1
  fi
  # DHCP em DUAS FASES (build108/M3a, segunda revisao - a
  # forma do build107 deixava o cliente residente sob o mesmo
  # 'timeout 45' da espera inicial: se o daemonizar demorasse
  # ou falhasse, o timeout matava justamente quem renova).
  # Antes das fases, encerra um udhcpc anterior desta
  # interface (reconexao) pelo pidfile (-p: sem ele o udhcpc
  # NAO grava pidfile - conferido no --help do BusyBox 1.37).
  PIDF=/var/run/udhcpc."$IFACE".pid
  if [ -f "$PIDF" ]; then
    kill "$(cat "$PIDF" 2>/dev/null)" 2>/dev/null
    sleep 1
  fi
  # Fase 1 - lease inicial, COM limite: '-n' sai se nao houver
  # lease apos as tentativas e '-q' sai logo apos obte-lo; o
  # timeout 45 e so o teto desta fase - ninguem fica residente
  # sob timeout. (A forma original -n -q SOZINHA era o bug do
  # M3a: obtinha o lease e morria, ninguem renovava.)
  if ! timeout 45 udhcpc -i "$IFACE" -n -q -t 6 -T 3 -p "$PIDF" >/dev/null 2>&1; then
    echo "associou, mas o DHCP nao respondeu" >&2
    return 1
  fi
  # Fase 2 - cliente RESIDENTE de renovacao, SEM timeout:
  # '-b' manda o udhcpc para o fundo; ele confirma o lease e
  # segue renovando sozinho (e tentando de novo se o roteador
  # cair). O pidfile passa a ser dele.
  # build109/G: os TRES descritores deserdados (</dev/null
  # >/dev/null 2>&1). Quem chama o rede.sh pelo motor C
  # (propria_os.propria, configuracoes.propria) le o stdout
  # por um pipe ate o EOF; se o residente herdasse o stdout,
  # o pipe nunca fecharia e o chamador travaria esperando
  # enquanto o udhcpc viver. Sem o </dev/null ele tambem
  # seguraria o stdin do chamador aberto pela vida toda.
  udhcpc -i "$IFACE" -b -p "$PIDF" </dev/null >/dev/null 2>&1
  IP=$(ip_de "$IFACE")
  [ -n "$IP" ] || { echo "sem endereco IP" >&2; return 1; }
  echo "$IP"
  return 0
}

case "$1" in
  aplicar)
    CABO=$(iface_cabo) && {
      [ "$(cat /sys/class/net/"$CABO"/carrier 2>/dev/null)" = "1" ] && {
        IPC=$(ip_de "$CABO")
        [ -n "$IPC" ] && { log "cabo ($CABO): $IPC"; grava_estado cabo "" "$IPC"; exit 0; }
      }
    }
    if [ -f "$CONF" ]; then
      SSID=$(sed -n 's/^wifi_ssid=//p' "$CONF" | head -1)
      SENHA=$(sed -n 's/^wifi_senha=//p' "$CONF" | head -1)
      if [ -n "$SSID" ]; then
        log "tentando a rede Wi-Fi salva: $SSID"
        IP=$(conectar_wifi "$SSID" "$SENHA") \
          && { log "Wi-Fi ($SSID): $IP"; grava_estado wifi "$SSID" "$IP"; exit 0; }
        log "Wi-Fi nao conectou; o aparelho segue sem rede"
      fi
    fi
    grava_estado semrede "" ""
    log "sem rede (cabo sem link e nenhum Wi-Fi salvo)"
    ;;
  escanear)
    IFACE=$(iface_wifi) || { echo "WIFIERR:sem interface Wi-Fi neste computador"; exit 0; }
    ip link set "$IFACE" up 2>/dev/null
    mkdir -p /var/run/wpa_supplicant
    if ! wpa_cli -i "$IFACE" ping 2>/dev/null | grep -q PONG; then
      printf 'ctrl_interface=/var/run/wpa_supplicant\n' > /tmp/rede-wpa-scan.conf
      chmod 600 /tmp/rede-wpa-scan.conf
      wpa_supplicant -B -i "$IFACE" -c /tmp/rede-wpa-scan.conf >>"$WPALOG" 2>&1
      # espera o supplicant responder (ate ~10 s): sob carga ele
      # demora mais que o 1 s fixo antigo para subir
      n=0
      while [ $n -lt 10 ]; do
        wpa_cli -i "$IFACE" ping 2>/dev/null | grep -q PONG && break
        sleep 1; n=$((n + 1))
      done
    fi
    wpa_cli -i "$IFACE" scan >/dev/null 2>&1
    # espera os resultados aparecerem (ate ~10 s por tentativa):
    # o primeiro scan, emitido logo apos o supplicant subir, pode
    # se perder enquanto ele/driver ainda inicializa — re-emite o
    # scan quando a janela volta vazia (ate 3 tentativas)
    RES=""
    tent=0
    while [ $tent -lt 3 ]; do
      n=0
      while [ $n -lt 10 ]; do
        RES=$(wpa_cli -i "$IFACE" scan_results 2>/dev/null \
          | awk -F'\t' 'NR>1 && $5!="" {print $5}' | sort -u)
        [ -n "$RES" ] && break
        sleep 1; n=$((n + 1))
      done
      [ -n "$RES" ] && break
      tent=$((tent + 1))
      [ $tent -lt 3 ] && wpa_cli -i "$IFACE" scan >/dev/null 2>&1
    done
    [ -n "$RES" ] && echo "$RES"
    ;;
  conectar)
    ARQ="$2"
    # build109/I (adendo): o ARQ traz a senha em texto puro.
    # O rm -f logo apos a leitura cobre o caminho normal e
    # os erros; estes traps cobrem a interrupcao (INT/TERM
    # ou queda) ENTRE o inicio e a leitura: o sinal desvia
    # para a saida, e o trap EXIT apaga o ARQ. (Depois da
    # leitura o arquivo ja nao existe e o trap e inocuo.)
    trap 'rm -f "$ARQ"' EXIT
    trap 'exit 1' INT TERM
    [ -f "$ARQ" ] || { echo "WIFIERR:arquivo de conexao ausente"; exit 0; }
    SSID=$(sed -n 's/^ssid=//p' "$ARQ" | head -1)
    SENHA=$(sed -n 's/^senha=//p' "$ARQ" | head -1)
    rm -f "$ARQ"
    [ -n "$SSID" ] || { echo "WIFIERR:rede nao escolhida"; exit 0; }
    if IP=$(conectar_wifi "$SSID" "$SENHA" 2>/tmp/rede-erro.txt); then
      grava_estado wifi "$SSID" "$IP"
      echo "WIFIOK:$IP"
    else
      echo "WIFIERR:$(cat /tmp/rede-erro.txt 2>/dev/null | head -1)"
    fi
    ;;
  estado)
    [ -f "$ESTADO" ] && cat "$ESTADO" || echo "semrede||"
    ;;
  *)
    echo "uso: rede.sh aplicar|escanear|conectar <arq>|estado" >&2
    exit 2
    ;;
esac
