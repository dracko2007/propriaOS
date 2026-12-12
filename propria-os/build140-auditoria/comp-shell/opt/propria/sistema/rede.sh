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
#   listar             (build140, auditoria 1.3) lista as redes
#                      salvas no rede.conf, na ordem: pares de
#                      linhas "SSID" e "1|0" (1 = tem senha
#                      salva), ou a linha "NENHUMA". E o formato
#                      que o app Configuracoes le (redes_de).
#   salvar-arquivo <a> (build140, auditoria 1.3) grava as redes
#                      do arquivo <a> (pares de linhas
#                      "SSID" e "senha", ate 4, o formato que o
#                      Configuracoes emite) no rede.conf,
#                      pre-criado 0600. Senha "********" mantem a
#                      senha ja salva daquele SSID. Sucesso:
#                      imprime "REDESOK:<n>" e sai 0; falha sai 1
#                      sem tocar no rede.conf anterior.
#
# A senha do Wi-Fi NUNCA aparece em log nem no estado: ela so
# existe no rede.conf (0600) da particao de dados e no
# wpa_supplicant.conf gerado EM RAM (/tmp) a cada conexao.
#
# O wpa_supplicant 2.10 do Alpine nao aceita a flag -f (log em
# arquivo): a saida dele e redirecionada para /tmp/rede.log.

# REDE_CONF/REDE_ESTADO permitem testar fora do OS (mesmo
# padrao do TAREFAS_DIR do tarefas.sh); sem eles, os caminhos
# da imagem.
CONF=${REDE_CONF:-/opt/propria/dados/.config/rede.conf}
ESTADO=${REDE_ESTADO:-/opt/propria/rede-estado.tmp}
# build140 (auditoria 3.7): os temporarios com segredo (o
# wpa_supplicant.conf com o PSK, o conf de scan, o log e o erro)
# saem dos nomes previsiveis em /tmp para um diretorio PRIVADO
# por usuario, modo 700: sem janela 0644, sem nome adivinhavel
# para pre-criar symlink, e cada sessao com o seu diretorio
# (o dono misto root/usuario do arquivo unico quebrava o
# conectar da outra sessao). Quem mais usava /tmp/rede-wpa.conf:
# ninguem - grep na arvore so achava este script.
REDETMP="/tmp/rede-$(id -u)"
if [ -L "$REDETMP" ]; then rm -f "$REDETMP"; fi
mkdir -p "$REDETMP" 2>/dev/null
chmod 700 "$REDETMP" 2>/dev/null
WPACONF="$REDETMP/rede-wpa.conf"
WPALOG="$REDETMP/rede.log"
SCANCONF="$REDETMP/rede-wpa-scan.conf"
ERROARQ="$REDETMP/rede-erro.txt"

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

grava_estado() {
  # build140 (auditoria 3.7): o ESTADO tambem nao segue symlink
  # nem nasce legivel: pre-criado 0600 com umask 077. O conteudo
  # nao e segredo (tipo|ssid|ip), mas o caminho e o mesmo padrao
  # dos demais arquivos deste script.
  [ -L "$ESTADO" ] && rm -f "$ESTADO"
  [ -e "$ESTADO" ] || (umask 077; : > "$ESTADO")
  printf '%s|%s|%s\n' "$1" "$2" "$3" > "$ESTADO"
}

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
  # build140 (auditoria 3.7): o conf nasce 0600 ANTES do PSK ser
  # escrito (umask 077 + pre-criacao), e um symlink pre-criado
  # no caminho e removido, nunca seguido.
  [ -L "$WPACONF" ] && rm -f "$WPACONF"
  (umask 077; : > "$WPACONF")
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
  } >> "$WPACONF"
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

# --- redes salvas: ate 4, no rede.conf (build140, 1.3) --------
# Formato no rede.conf (compativel com o que instalador, shell e
# desktop ja gravavam para a rede unica):
#   wifi_ssid=<principal>    wifi_senha=<senha>
#   wifi_ssid_2=<reserva 2>  wifi_senha_2=<senha>
#   wifi_ssid_3=<reserva 3>  wifi_senha_3=<senha>
#   wifi_ssid_4=<reserva 4>  wifi_senha_4=<senha>
chave_slot() { # $1=slot $2=ssid|senha -> nome da chave
  if [ "$1" -eq 1 ]; then echo "wifi_$2"; else echo "wifi_$2_$1"; fi
}
ler_slot() { # $1=slot -> $SSID_S/$SENHA_S (vazios se nao houver)
  SSID_S=$(sed -n "s/^$(chave_slot "$1" ssid)=//p" "$CONF" 2>/dev/null | head -1)
  SENHA_S=$(sed -n "s/^$(chave_slot "$1" senha)=//p" "$CONF" 2>/dev/null | head -1)
}
senha_salva_de() { # $1=ssid -> senha salva dele, em qualquer slot
  i=1
  while [ $i -le 4 ]; do
    ler_slot $i
    if [ "$SSID_S" = "$1" ]; then printf '%s' "$SENHA_S"; return 0; fi
    i=$((i + 1))
  done
  printf '%s' ""
}

aplicar_wifi_salvas() {
  # Tenta as redes salvas NA ORDEM (a 1a e a principal; as
  # outras sao reservas - o fallback prometido na tela de
  # Configuracoes). Devolve 0 na primeira que conectar.
  i=1
  while [ $i -le 4 ]; do
    ler_slot $i
    if [ -n "$SSID_S" ]; then
      log "tentando a rede Wi-Fi salva $i: $SSID_S"
      if IP=$(conectar_wifi "$SSID_S" "$SENHA_S"); then
        log "Wi-Fi ($SSID_S): $IP"
        grava_estado wifi "$SSID_S" "$IP"
        return 0
      fi
      log "rede salva $i ($SSID_S) nao conectou; tentando a proxima"
    fi
    i=$((i + 1))
  done
  return 1
}

case "$1" in
  aplicar)
    CABO=$(iface_cabo) && {
      [ "$(cat /sys/class/net/"$CABO"/carrier 2>/dev/null)" = "1" ] && {
        IPC=$(ip_de "$CABO")
        [ -n "$IPC" ] && { log "cabo ($CABO): $IPC"; grava_estado cabo "" "$IPC"; exit 0; }
      }
    }
    # build140 (auditoria 1.3): o aplicar itera TODAS as redes
    # salvas, na ordem, ate uma conectar (fallback entre elas).
    if [ -f "$CONF" ]; then
      aplicar_wifi_salvas && exit 0
      log "Wi-Fi nao conectou em nenhuma rede salva; o aparelho segue sem rede"
    fi
    grava_estado semrede "" ""
    log "sem rede (cabo sem link e nenhum Wi-Fi salvo)"
    ;;
  escanear)
    IFACE=$(iface_wifi) || { echo "WIFIERR:sem interface Wi-Fi neste computador"; exit 0; }
    ip link set "$IFACE" up 2>/dev/null
    mkdir -p /var/run/wpa_supplicant
    if ! wpa_cli -i "$IFACE" ping 2>/dev/null | grep -q PONG; then
      # build140 (auditoria 3.7): mesmo padrao do WPACONF -
      # diretorio privado por usuario, nasce 0600, sem symlink.
      [ -L "$SCANCONF" ] && rm -f "$SCANCONF"
      (umask 077; printf 'ctrl_interface=/var/run/wpa_supplicant\n' > "$SCANCONF")
      chmod 600 "$SCANCONF"
      wpa_supplicant -B -i "$IFACE" -c "$SCANCONF" >>"$WPALOG" 2>&1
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
    if IP=$(conectar_wifi "$SSID" "$SENHA" 2>"$ERROARQ"); then
      grava_estado wifi "$SSID" "$IP"
      echo "WIFIOK:$IP"
    else
      echo "WIFIERR:$(cat "$ERROARQ" 2>/dev/null | head -1)"
    fi
    ;;
  listar)
    # Formato que o Configuracoes le (redes_de): pares de
    # linhas SSID / tem-senha(1|0), na ordem salva; "NENHUMA"
    # quando nao ha rede salva.
    [ -f "$CONF" ] || { echo "NENHUMA"; exit 0; }
    ACHOU=""
    i=1
    while [ $i -le 4 ]; do
      ler_slot $i
      if [ -n "$SSID_S" ]; then
        ACHOU=1
        echo "$SSID_S"
        [ -n "$SENHA_S" ] && echo "1" || echo "0"
      fi
      i=$((i + 1))
    done
    [ -n "$ACHOU" ] || echo "NENHUMA"
    ;;
  salvar-arquivo)
    # Entrada: pares de linhas SSID/senha (o arquivo 0600 que o
    # Configuracoes monta). Grava no rede.conf PRE-CRIADO 0600
    # (tmp no mesmo diretorio + mv: nunca um rede.conf legivel
    # nem meio-escrito). So anuncia sucesso com REDESOK e exit
    # 0 - o chamador confere os dois antes de dizer "salvas".
    ARQ="$2"
    [ -f "$ARQ" ] || { echo "rede: salvar-arquivo sem arquivo" >&2; exit 1; }
    N=0
    L1=""; P1=""; L2=""; P2=""; L3=""; P3=""; L4=""; P4=""
    while IFS= read -r S_LINHA && [ $N -lt 4 ]; do
      IFS= read -r P_LINHA || P_LINHA=""
      [ -n "$S_LINHA" ] || continue
      # "********" = a senha ja salva daquele SSID (a tela
      # mostra assim a senha que nao foi redigitada).
      [ "$P_LINHA" = "********" ] && P_LINHA=$(senha_salva_de "$S_LINHA")
      N=$((N + 1))
      case $N in
        1) L1="$S_LINHA"; P1="$P_LINHA" ;;
        2) L2="$S_LINHA"; P2="$P_LINHA" ;;
        3) L3="$S_LINHA"; P3="$P_LINHA" ;;
        4) L4="$S_LINHA"; P4="$P_LINHA" ;;
      esac
    done < "$ARQ"
    [ $N -ge 1 ] || { echo "rede: nenhuma rede no arquivo" >&2; exit 1; }
    mkdir -p "$(dirname "$CONF")"
    [ -L "$CONF" ] && rm -f "$CONF"
    TMP="${CONF}.tmp.$$"
    (umask 077; : > "$TMP") || exit 1
    {
      [ -n "$L1" ] && printf 'wifi_ssid=%s\nwifi_senha=%s\n' "$L1" "$P1"
      [ -n "$L2" ] && printf 'wifi_ssid_2=%s\nwifi_senha_2=%s\n' "$L2" "$P2"
      [ -n "$L3" ] && printf 'wifi_ssid_3=%s\nwifi_senha_3=%s\n' "$L3" "$P3"
      [ -n "$L4" ] && printf 'wifi_ssid_4=%s\nwifi_senha_4=%s\n' "$L4" "$P4"
    } >> "$TMP"
    chmod 600 "$TMP"
    mv "$TMP" "$CONF" || { rm -f "$TMP"; exit 1; }
    chmod 600 "$CONF"
    echo "REDESOK:$N"
    ;;
  estado)
    [ -f "$ESTADO" ] && cat "$ESTADO" || echo "semrede||"
    ;;
  *)
    echo "uso: rede.sh aplicar|escanear|conectar <arq>|estado|listar|salvar-arquivo <arq>" >&2
    exit 2
    ;;
esac
