#!/bin/sh
# Propria OS: aplica UMA senha a todos os servicos do NAS.
# A senha e lida da primeira linha do stdin. Quem chama e o
# assistente de primeira inicializacao (assistente-senha.sh);
# tambem serve para troca manual de senha pelo console.
# Usuarios: 'nas' (sistema/FTP/SSH/Samba) e 'admin' (painel/torrent).
IFS= read -r SENHA || exit 1
[ -n "$SENHA" ] || { echo "aplicar-senha: senha vazia"; exit 1; }
case "$SENHA" in
  *:*)
    echo "aplicar-senha: a senha nao pode conter ':'"
    exit 1
    ;;
esac
DADOS=/opt/propria/dados
mountpoint -q "$DADOS" || { echo "aplicar-senha: disco de dados nao montado"; exit 1; }
mkdir -p "$DADOS/.config"

# 1) Usuario do sistema 'nas' (FTP/SSH) + hash salvo no disco NA HORA
#    (nao espera o desligamento: queda de energia nao perde a senha).
grep -q '^nas:' /etc/passwd || /etc/local.d/05-usuarios.start >/dev/null 2>&1
printf 'nas:%s\n' "$SENHA" | chpasswd
grep '^nas:' /etc/shadow > "$DADOS/.config/usuarios.shadow.tmp" \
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
echo "aplicar-senha: concluido"
