#!/bin/sh
# Propria OS: aplica UMA senha a todos os servicos do NAS.
# A senha e lida da primeira linha do stdin. Quem chama e o
# assistente de primeira inicializacao (assistente-senha.sh);
# tambem serve para troca manual de senha pelo console.
# Usuarios: 'nas' (sistema/FTP/SSH/Samba) e 'admin' (painel/torrent).
#
# Propria OS 9.1 - parametrizacao para o INSTALADOR:
#   PROPRIA_BASE_DADOS  base de dados alvo (padrao:
#                       /opt/propria/dados - comportamento original).
#   PROPRIA_MODO_ALVO=1 modo "alvo de instalacao": NADA e aplicado
#                       no sistema em execucao (sem chpasswd, sem
#                       matar/reiniciar servicos). So os artefatos
#                       de arquivo sao gravados na base alvo:
#                       .config/usuarios.shadow, .config/passdb.tdb,
#                       .config/filebrowser.db, o qBittorrent.conf e
#                       a marca .config/senha-definida. Assim o
#                       primeiro boot do sistema instalado ja sobe
#                       com a senha valendo e SEM rodar o assistente.
IFS= read -r SENHA || exit 1
[ -n "$SENHA" ] || { echo "aplicar-senha: senha vazia"; exit 1; }
case "$SENHA" in
  *:*)
    echo "aplicar-senha: a senha nao pode conter ':'"
    exit 1
    ;;
esac
DADOS=${PROPRIA_BASE_DADOS:-/opt/propria/dados}
ALVO=${PROPRIA_MODO_ALVO:-}
if [ -n "$ALVO" ]; then
  [ -d "$DADOS" ] || { echo "aplicar-senha: base alvo $DADOS nao existe"; exit 1; }
else
  mountpoint -q "$DADOS" || { echo "aplicar-senha: disco de dados nao montado"; exit 1; }
fi
mkdir -p "$DADOS/.config"
# build109/I (+ adendo): a cadeia "grava usuarios.shadow.tmp
# && chmod && mv" dos blocos abaixo so apaga o tmp no caminho
# feliz. Se ela quebrar no meio (erro, interrupcao, queda), o
# tmp - que contem os HASHES de senha de todos os usuarios -
# ficaria esquecido em .config e entraria no backup
# automatico. Mecanismo: o trap EXIT apaga o tmp em qualquer
# saida, e INT/TERM sao desviados para a saida (que dispara
# o EXIT) - juntos, equivalem a um 'rm -f' em EXIT INT TERM,
# sem retomar a execucao depois do sinal. Depois do mv o
# caminho nao existe mais e o rm -f e inocuo. (Segunda
# camada: o backup.py tambem exclui *.tmp da copia de
# .config.)
trap 'rm -f "$DADOS/.config/usuarios.shadow.tmp"' EXIT
trap 'exit 1' INT TERM

if [ -n "$ALVO" ]; then
  # 1-ALVO) Usuario 'nas': grava o hash sha512crypt direto no
  # usuarios.shadow da base alvo (o 05-usuarios.start do sistema
  # instalado le esse arquivo no boot e o aplica ao /etc/shadow).
  HASH=$(printf '%s\n' "$SENHA" | openssl passwd -6 -stdin)
  [ -n "$HASH" ] || { echo "aplicar-senha: falha ao gerar o hash"; exit 1; }
  DIAS=$(( $(date +%s) / 86400 ))
  # preserva as linhas dos demais usuarios (edicao Server, Etapa 8):
  # este arquivo e COMPARTILHADO com o usuarios.py - nunca regrava-lo
  # so com a linha do nas (a versao antiga apagava os outros hashes).
  { grep -v '^nas:' "$DADOS/.config/usuarios.shadow" 2>/dev/null
    printf 'nas:%s:%s:0:99999:7:::\n' "$HASH" "$DIAS"
  } > "$DADOS/.config/usuarios.shadow.tmp" \
    && chmod 600 "$DADOS/.config/usuarios.shadow.tmp" \
    && mv "$DADOS/.config/usuarios.shadow.tmp" "$DADOS/.config/usuarios.shadow"
  echo "aplicar-senha: usuario do sistema 'nas' gravado no alvo"

  # 2-ALVO) Samba: smb.conf temporario igual ao do sistema, mas com
  # os caminhos apontando para a base alvo; o smbpasswd grava la.
  SMBC=/tmp/smb-alvo.$$.conf
  sed "s|/opt/propria/dados|$DADOS|g" /etc/samba/smb.conf > "$SMBC" 2>/dev/null \
    || sed "s|/opt/propria/dados|$DADOS|g" /opt/propria/componentes/servicos/etc/samba/smb.conf > "$SMBC"
  printf '%s\n%s\n' "$SENHA" "$SENHA" | smbpasswd -c "$SMBC" -a -s nas
  rm -f "$SMBC"
  echo "aplicar-senha: Samba gravado no alvo"

  # 3-ALVO) qBittorrent: escreve o conf no perfil da base alvo com
  # o hash PBKDF2 da senha (mesmo formato do 20-torrent.start).
  QDIR="$DADOS/.qbit-profile/qBittorrent/config"
  mkdir -p "$QDIR" "$DADOS/downloads"
  HASHQ=$(printf '%s' "$SENHA" | python3 /opt/propria/sistema/qbit-hash.py)
  printf '[Preferences]\nDownloads\\SavePath=/opt/propria/dados/downloads/\nWebUI\\Port=8080\nWebUI\\Username=admin\nWebUI\\Password_PBKDF2=%s\n' "$HASHQ" > "$QDIR/qBittorrent.conf"
  # build107/B1: a arvore do perfil nasce do usuario qbit tambem
  # no modo ALVO (o caminho vivo ja fazia; aqui faltava e so o
  # 20-torrent.start do boot corrigia depois).
  chown -R qbit "$DADOS/.qbit-profile" 2>/dev/null
  echo "aplicar-senha: qBittorrent gravado no alvo"

  # 4-ALVO) Painel web (File Browser): banco criado/atualizado na
  # base alvo pela CLI (operacao so de arquivo, sem servico).
  # build107/S2: a CLI do File Browser v2.32 SO aceita a senha
  # pela linha de comando ('users add <nome> <senha>' /
  # '--password') - nao ha stdin nem variavel de ambiente para
  # isso (provado contra o binario embarcado). A exposicao em
  # /proc/<pid>/cmdline e mitigada pelo hidepid=2 do /proc
  # (10-firewall.start, servicos): so root e o dono leem o argv.
  DB="$DADOS/.config/filebrowser.db"
  if [ -f "$DB" ]; then
    /usr/bin/filebrowser -d "$DB" users update admin --password "$SENHA" >/dev/null 2>&1
  else
    /usr/bin/filebrowser -d "$DB" config init >/dev/null 2>&1
    /usr/bin/filebrowser -d "$DB" config set --branding.name "Propria NAS" >/dev/null 2>&1
    /usr/bin/filebrowser -d "$DB" users add admin "$SENHA" --perm.admin --locale pt-br >/dev/null 2>&1
  fi
  echo "aplicar-senha: painel web gravado no alvo"

  # 5-ALVO) Marca: o assistente NAO roda no sistema instalado.
  touch "$DADOS/.config/senha-definida"
  echo "aplicar-senha: concluido (modo alvo)"
  exit 0
fi

# 1) Usuario do sistema 'nas' (FTP/SSH) + hash salvo no disco NA HORA
#    (nao espera o desligamento: queda de energia nao perde a senha).
grep -q '^nas:' /etc/passwd || /etc/local.d/05-usuarios.start >/dev/null 2>&1
printf 'nas:%s\n' "$SENHA" | chpasswd
{ grep -v '^nas:' "$DADOS/.config/usuarios.shadow" 2>/dev/null
  grep '^nas:' /etc/shadow
} > "$DADOS/.config/usuarios.shadow.tmp" \
  && chmod 600 "$DADOS/.config/usuarios.shadow.tmp" \
  && mv "$DADOS/.config/usuarios.shadow.tmp" "$DADOS/.config/usuarios.shadow"
echo "aplicar-senha: usuario do sistema 'nas' atualizado"

# 2) Samba: o smbd le o passdb a cada login (nao precisa reiniciar).
mkdir -p /var/lib/samba/private
printf '%s\n%s\n' "$SENHA" "$SENHA" | smbpasswd -a -s nas
echo "aplicar-senha: Samba atualizado"

# 3) qBittorrent: para o servico, troca o hash no qBittorrent.conf
#    (gerado na hora pelo qbit-hash.py) e reinicia pelo starter.
CONF="$DADOS/.qbit-profile/qBittorrent/config/qBittorrent.conf"
[ -f "$CONF" ] || /etc/local.d/20-torrent.start >/dev/null 2>&1
killall qbittorrent-nox 2>/dev/null
sleep 1
HASH=$(printf '%s' "$SENHA" | python3 /opt/propria/sistema/qbit-hash.py)
if grep -q 'Password_PBKDF2' "$CONF"; then
  sed -i "s|^WebUI\\\\Password_PBKDF2=.*|WebUI\\\\Password_PBKDF2=$HASH|" "$CONF"
else
  printf 'WebUI\\Password_PBKDF2=%s\n' "$HASH" >> "$CONF"
fi
grep -q 'WebUI\\Username' "$CONF" || printf 'WebUI\\Username=admin\n' >> "$CONF"
chown -R qbit "$DADOS/.qbit-profile" 2>/dev/null
/etc/local.d/20-torrent.start >/dev/null 2>&1
echo "aplicar-senha: qBittorrent atualizado"

# 4) Painel web (File Browser): se o banco nao existe, cria com a
#    senha; se existe, para o servico, atualiza via CLI e reinicia.
#    Senha via argv e o unico caminho da CLI v2.32 - ver a nota
#    build107/S2 no bloco 4-ALVO (mitigacao: hidepid=2 no /proc).
DB="$DADOS/.config/filebrowser.db"
if [ -f "$DB" ]; then
  killall filebrowser 2>/dev/null
  sleep 1
  /usr/bin/filebrowser -d "$DB" users update admin --password "$SENHA" >/dev/null 2>&1
else
  /usr/bin/filebrowser -d "$DB" config init >/dev/null 2>&1
  /usr/bin/filebrowser -d "$DB" config set --branding.name "Propria NAS" >/dev/null 2>&1
  /usr/bin/filebrowser -d "$DB" users add admin "$SENHA" --perm.admin --locale pt-br >/dev/null 2>&1
fi
/etc/local.d/50-webui.start >/dev/null 2>&1
echo "aplicar-senha: painel web atualizado"

# 5) Marca de "senha definida": o assistente nao roda de novo.
touch "$DADOS/.config/senha-definida"

# 6) Etapa 6 (D2): registra o EVENTO na corrente de eventos
#    (dados/.sistema/eventos.log) - so o evento, nunca a senha.
if [ -f /opt/propria/sistema/evento.py ]; then
  python3 /opt/propria/sistema/evento.py registrar "senha-definida" >/dev/null 2>&1 || true
fi
echo "aplicar-senha: concluido"
