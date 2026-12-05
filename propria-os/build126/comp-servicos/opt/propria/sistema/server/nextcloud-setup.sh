#!/bin/sh
# Propria OS Server (Etapa 8): primeira ativacao do Nextcloud.
# Roda UMA vez (marca dados/.sistema/nextcloud-ativo), chamado pelo
# servidor.sh depois de instalar os pacotes. Persistencia no disco
# de dados:
#   dados/.sistema/nextcloud/data    arquivos dos usuarios do NC
#   dados/.sistema/nextcloud/config  a config do NC - o pacote
#     Alpine guarda a config em /etc/nextcloud e o diretorio
#     config/ do webroot e um LINK para la; o servidor.sh liga
#     /etc/nextcloud -> esta pasta a cada boot (/etc e RAM).
# Banco: sqlite (arquivo dentro de data/). Admin: usuario 'admin'
# com senha ALEATORIA gravada em dados/.config/nextcloud-admin.txt
# (600) - nao ha senha de fabrica conhecida; quem tem root le o
# arquivo. Os usuarios criados pelo comando 'usuarios' ganham conta
# no NC com a mesma senha (usuarios.py, melhor esforco).
# OCC: o pacote Alpine NAO traz o script 'occ' - o equivalente e
# 'php82 console.php' dentro do webroot (o occ oficial so inclui o
# console.php).
set -e
NC=/usr/share/webapps/nextcloud
BASE=/opt/propria/dados/.sistema/nextcloud
DATA=$BASE/data
CFG=$BASE/config
mkdir -p "$DATA" "$CFG"
# Primeira vez: semeia a config persistente com a de fabrica do
# pacote (/etc/nextcloud de verdade, antes de virar link).
if [ ! -f "$CFG/config.php" ] && [ -f /etc/nextcloud/config.php ] && [ ! -L /etc/nextcloud ]; then
  cp -a /etc/nextcloud/. "$CFG/"
fi
# O php-fpm roda como nobody neste desenho; dados e config sao dele.
chown -R nobody:nogroup "$BASE" 2>/dev/null || chown -R nobody "$BASE"
chmod 700 "$BASE" "$DATA"
# Diretorio gravavel de apps do config de fabrica (ver servidor.sh):
# sem ele o occ morre com "Environment not properly prepared".
mkdir -p /var/lib/nextcloud/apps
chown -R nobody:nogroup /var/lib/nextcloud 2>/dev/null \
  || chown -R nobody /var/lib/nextcloud
# PONTO CRITICO (correcao Etapa 8): o occ resolve a config pelo
# link config/ do webroot -> /etc/nextcloud. Na PRIMEIRA ativacao
# o /etc/nextcloud ainda e o diretorio de fabrica (root, sem
# escrita para o nobody) e o maintenance:install morre com
# "Cannot write into config directory" SEM instalar nada - foi o
# que aconteceu no aceite (a config persistente ficou a de
# fabrica e o servico web respondia 500). O link para a config
# persistente tem de existir ANTES do occ:
rm -rf /etc/nextcloud
ln -s "$CFG" /etc/nextcloud
if [ ! -f /opt/propria/dados/.config/nextcloud-admin.txt ]; then
  RAND=$(head -c 18 /dev/urandom | od -An -tx1 | tr -d '[:space:]')
  # build110/Porta A: o arquivo nasce 0600 ANTES da senha
  # (antes: printf criava 0644 e o chmod vinha depois).
  install -m 600 /dev/null /opt/propria/dados/.config/nextcloud-admin.txt
  printf '%s\n' "$RAND" > /opt/propria/dados/.config/nextcloud-admin.txt
  chmod 600 /opt/propria/dados/.config/nextcloud-admin.txt
fi
ADMINPW=$(head -1 /opt/propria/dados/.config/nextcloud-admin.txt)
su nobody -s /bin/sh -c "cd $NC && php82 console.php maintenance:install \
  --database sqlite --database-name nextcloud \
  --admin-user admin --admin-pass '$ADMINPW' \
  --data-dir '$DATA'" 2>&1
su nobody -s /bin/sh -c "cd $NC && php82 console.php config:system:set trusted_domains 1 --value='*'" 2>&1 || true
su nobody -s /bin/sh -c "cd $NC && php82 console.php config:system:set overwrite.cli.url --value='http://127.0.0.1:8083'" 2>&1 || true
# Verificacao REAL (o console.php devolve 0 mesmo quando nao
# instala - sucesso falso medido no aceite): a config persistente
# tem de ter instanceid e o banco tem de existir no data/.
if ! grep -q "instanceid" "$CFG/config.php" 2>/dev/null; then
  echo "nextcloud: ERRO - a instalacao NAO gravou a config persistente"
  exit 1
fi
touch /opt/propria/dados/.sistema/nextcloud-ativo
echo "nextcloud: instalacao concluida (admin em .config/nextcloud-admin.txt)"
