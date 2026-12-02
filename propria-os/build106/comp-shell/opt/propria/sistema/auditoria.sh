#!/bin/sh
# ============================================================
# Propria OS - auditoria da Muse (shell 9.5.3).
#
# Acesso de auditoria pedido e aprovado pelo dono da maquina:
# a Muse (assistente) pode entrar NESTA maquina para analisar
# e auditar o sistema - somente pela rede privada dele
# (Tailscale), somente com a chave dela, e somente enquanto
# ELE deixar ligado. Padrao: DESLIGADO.
#
# Pecas:
#   - usuario de sistema 'muse': SEM senha (campo '*' no
#     shadow: login por senha e impossivel), home no disco de
#     dados; entra so pela chave publica em muse-auditoria.pub
#     (a chave privada fica na maquina da Muse, nunca sai).
#   - portao no firewall: tabela nft propria 'auditoria'
#     (prioridade -10, antes da tabela principal). DESLIGADO =
#     portao FECHADO: pacotes da interface tailscale0 para as
#     portas 22 (SSH) e 3389 (RDP) sao descartados - derruba
#     ate sessao aberta. LIGADO = portao aberto (tabela some)
#     e a chave instalada. Na rede local (LAN) nada muda.
#   - estado persistido em dados/.config/auditoria.conf e
#     reaplicado a cada boot pelo 10-firewall.start (servicos).
#   - ligar/desligar viram elos da corrente de eventos
#     (evento.py); um vigia (auditoria-logins.sh) registra
#     cada login SSH na mesma corrente.
#
# Uso: auditoria.sh estado|ligar|desligar|aplicar
# A saida de 'estado' e 'ligar' e em CHAVE=valor (o shell
# formata para o usuario). NUNCA imprime chave privada nem
# senha: este arquivo so conhece a chave PUBLICA.
# ============================================================

DADOS=/opt/propria/dados
CONF=$DADOS/.config/auditoria.conf
CASA=$DADOS/.config/muse
PUB=/opt/propria/sistema/muse-auditoria.pub
EVENTO="python3 /opt/propria/sistema/evento.py"
NFT_ARQ=/tmp/auditoria-gate.nft
USUARIO=muse
USUARIO_TESTE=muse-teste

registrar() {
  $EVENTO registrar "$1" >/dev/null 2>&1 || true
}

ler_estado() {
  if [ -f "$CONF" ] && grep -q '^estado=ligado' "$CONF" 2>/dev/null; then
    echo ligado
  else
    echo desligado
  fi
}

gravar_estado() {
  mkdir -p "$DADOS/.config" 2>/dev/null
  printf 'estado=%s\n' "$1" > "$CONF" 2>/dev/null
  chmod 600 "$CONF" 2>/dev/null
}

# Usuario 'muse': criado sem senha utilizavel (campo '*'),
# home no disco de dados. Idempotente.
garantir_usuario() {
  if ! id "$USUARIO" >/dev/null 2>&1; then
    mkdir -p "$CASA"
    adduser -D -h "$CASA" -s /bin/sh "$USUARIO" >/dev/null 2>&1
  fi
  # senha impossivel: '*' = nenhuma senha confere, nunca.
  if [ -f /etc/shadow ] && grep -q "^$USUARIO:" /etc/shadow 2>/dev/null; then
    sed -i "s|^$USUARIO:[^:]*:|$USUARIO:*:|" /etc/shadow 2>/dev/null
  fi
  mkdir -p "$CASA/.ssh"
  chmod 700 "$CASA" "$CASA/.ssh" 2>/dev/null
  chown -R "$USUARIO" "$CASA" 2>/dev/null
}

instalar_chave() {
  [ -f "$PUB" ] || return 1
  mkdir -p "$CASA/.ssh"
  cp "$PUB" "$CASA/.ssh/authorized_keys"
  chmod 700 "$CASA" "$CASA/.ssh"
  chmod 600 "$CASA/.ssh/authorized_keys"
  chown -R "$USUARIO" "$CASA" 2>/dev/null
}

remover_chave() {
  rm -f "$CASA/.ssh/authorized_keys" 2>/dev/null
}

# Portao FECHADO (auditoria desligada): descarta 22/3389
# vindos da tailscale0, antes da tabela principal aceitar.
portao_fechar() {
  modprobe nf_tables 2>/dev/null
  modprobe nft_ct 2>/dev/null
  cat > "$NFT_ARQ" <<'EOF'
table inet auditoria {
    chain input {
        type filter hook input priority -10; policy accept;
        iifname "tailscale0" tcp dport { 22, 3389 } drop
    }
}
EOF
  nft delete table inet auditoria 2>/dev/null
  nft -f "$NFT_ARQ" 2>/dev/null
}

portao_abrir() {
  nft delete table inet auditoria 2>/dev/null
}

portao_estado() {
  if nft list table inet auditoria >/dev/null 2>&1; then
    echo fechado
  else
    echo aberto
  fi
}

# Tailscale: tailscaled ja sobe no boot (70-vpn.start).
ts_info() {
  TS_ST=parado
  TS_IP=""
  if command -v tailscale >/dev/null 2>&1; then
    S=$(tailscale status 2>&1 | head -3)
    case "$S" in
      *Logged*out*|*"login"*|*"stopped"*|"")
        TS_ST=aguardando-login ;;
      *)
        TS_ST=conectado
        TS_IP=$(tailscale ip -4 2>/dev/null | head -1) ;;
    esac
  fi
}

iniciar_vigia() {
  if [ -f /opt/propria/sistema/auditoria-logins.sh ]; then
    /bin/sh /opt/propria/sistema/auditoria-logins.sh iniciar >/dev/null 2>&1 || true
  fi
}

cmd_aplicar() {
  # Boot: reaplica o estado persistido, sem registrar evento
  # (nada mudou de estado). Dados nao montado = nada a fazer.
  mountpoint -q "$DADOS" || exit 0
  if [ "$(ler_estado)" = "ligado" ]; then
    garantir_usuario
    instalar_chave
    portao_abrir
  else
    if id "$USUARIO" >/dev/null 2>&1; then
      remover_chave
    fi
    portao_fechar
  fi
  iniciar_vigia
}

cmd_ligar() {
  mountpoint -q "$DADOS" || { echo "ERRO=disco de dados nao montado"; exit 1; }
  [ -f "$PUB" ] || { echo "ERRO=chave publica da auditoria nao encontrada"; exit 1; }
  gravar_estado ligado
  garantir_usuario
  instalar_chave
  portao_abrir
  registrar "auditoria ligada (acesso da Muse por Tailscale, so com chave)"
  iniciar_vigia
  # Tailscale: se ainda nao vinculou, dispara o 'tailscale up'
  # destacado (mesmo fluxo do comando 'conectar'): o link de
  # login fica em .config/tailscale-login.txt.
  ts_info
  if [ "$TS_ST" != "conectado" ]; then
    nohup tailscale up > "$DADOS/.config/tailscale-login.txt" 2>&1 &
    TS_ST=aguardando-login
    TS_IP=""
  fi
  echo "ESTADO=ligado"
  echo "TS=$TS_ST"
  echo "TS_IP=$TS_IP"
}

cmd_desligar() {
  gravar_estado desligado
  remover_chave
  portao_fechar
  registrar "auditoria desligada (acesso da Muse encerrado)"
  echo "ESTADO=desligado"
}

cmd_estado() {
  echo "ESTADO=$(ler_estado)"
  if id "$USUARIO" >/dev/null 2>&1; then echo "USUARIO=existe"; else echo "USUARIO=ausente"; fi
  if [ -f "$CASA/.ssh/authorized_keys" ]; then echo "CHAVE=instalada"; else echo "CHAVE=ausente"; fi
  echo "PORTAO=$(portao_estado)"
  ts_info
  echo "TS=$TS_ST"
  echo "TS_IP=$TS_IP"
  if id "$USUARIO_TESTE" >/dev/null 2>&1; then echo "TESTE=existe"; else echo "TESTE=ausente"; fi
  if netstat -ltn 2>/dev/null | grep -q ':3389 '; then echo "RDP=ouvindo"; else echo "RDP=indisponivel"; fi
}

case "$1" in
  aplicar)  cmd_aplicar ;;
  ligar)    cmd_ligar ;;
  desligar) cmd_desligar ;;
  estado)   cmd_estado ;;
  *) echo "uso: auditoria.sh estado|ligar|desligar|aplicar" >&2; exit 2 ;;
esac
