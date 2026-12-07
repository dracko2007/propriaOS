#!/bin/sh
# Propria OS Server (Etapa 8): sobe os servicos da edicao Server.
#
# Quem chama e o fim do 40-midia.start (starter que JA existe na
# imagem 9.1 - starters novos em /etc/local.d nunca entram na fila
# do servico 'local', defeito provado nas Etapas 6/7 e corrigido na
# estrutural/build97). Log: dados/.sistema/server.log.
#
# Pacotes: a raiz do Propria OS e RAM (diskless) - NADA instalado
# por apk sobrevive ao boot. Por isso o desenho OTA da Etapa 8 e:
# os .apk do fechamento viajam DENTRO do componente, em
# /opt/propria/pacotes-server/ (xrdp) e /opt/propria/pacotes-
# nextcloud/ (Nextcloud), e este script instala com
# 'apk add --allow-untrusted' UMA VEZ POR BOOT, com a guarda
# 'apk info -e' pedida pelo desenho (se ja estiver instalado neste
# boot, nao reinstala). A instalacao e local (arquivos do proprio
# componente), sem rede.
# --force-non-repository: o apk de um sistema diskless RECUSA
# pacote fora de repositorio ("would be lost on next reboot") -
# aqui a perda e o desenho (a raiz e RAM e reinstalamos a cada
# boot a partir do componente, que persiste no disco de dados).
DADOS=/opt/propria/dados
SIS=$DADOS/.sistema
SRV=/opt/propria/sistema/server
mkdir -p "$SIS"
exec >> "$SIS/server.log" 2>&1
echo "=== servidor.sh $(date) ==="
evento() {
  [ -f /opt/propria/sistema/evento.py ] && \
    python3 /opt/propria/sistema/evento.py registrar "$1" >/dev/null 2>&1
}

# ---------- (b) xrdp: acesso remoto a Propria UX ----------
if [ -d /opt/propria/pacotes-server ]; then
  if ! apk info -e xrdp >/dev/null 2>&1; then
    echo "server: instalando pacotes do xrdp deste boot..."
    if apk add --allow-untrusted --force-non-repository /opt/propria/pacotes-server/*.apk; then
      evento "servidor-pacotes-instalados: xrdp"
    else
      echo "server: ERRO na instalacao dos pacotes do xrdp"
    fi
  fi
fi
if apk info -e xrdp >/dev/null 2>&1; then
  # Config DESTE desenho (o apk acabou de instalar os arquivos de
  # fabrica por cima - a raiz e RAM): os modelos vivem em
  # sistema/server/xrdp/ e sao copiados a cada boot.
  cp "$SRV/xrdp/xrdp.ini" /etc/xrdp/xrdp.ini
  cp "$SRV/xrdp/sesman.ini" /etc/xrdp/sesman.ini
  cp "$SRV/xrdp/startwm.sh" /etc/xrdp/startwm.sh
  # 755 EXPLICITO (correcao Etapa 8): o modelo viaja 770 e o cp +
  # 'chmod +x' deixava o arquivo 751 - executavel mas ILEGIVEL
  # para o usuario da sessao. Script via shebang precisa de
  # LEITURA: o sesman via o startwm morrer com codigo 2 em 0s e
  # derrubava a sessao (medido: 'sh: can't open ... Permission
  # denied' rodando como a usuaria).
  chmod 755 /etc/xrdp/startwm.sh
  # Certificado: reaproveita o TLS unico do NAS (dados/.config/
  # tls.pem, gerado pelo 30-ftp/40-midia); copias em /etc/xrdp
  # (RAM) com 600 porque o xrdp le como root na subida.
  CERT=$DADOS/.config/tls.pem
  if [ ! -f "$CERT" ]; then
    openssl req -x509 -newkey rsa:2048 -keyout "$CERT" -out "$CERT" \
      -days 3650 -nodes -subj "/CN=propriaos" >/dev/null 2>&1 && chmod 600 "$CERT"
  fi
  cp "$CERT" /etc/xrdp/cert.pem
  cp "$CERT" /etc/xrdp/key.pem
  chmod 600 /etc/xrdp/cert.pem /etc/xrdp/key.pem
  # Permissoes da sessao remota: os componentes viajam com modos
  # de grupo (660/770, pensados para a sessao local que roda como
  # root). A sessao remota roda como o usuario comum - sem estes
  # chmods ela nao consegue nem LER o sessao-remota.sh (o startwm
  # morria com codigo 2 em 0s, medido no aceite) nem executar o
  # motor ou ler os apps/icones. Idempotente, como root, por boot.
  # build138: a travessia dos DOIS diretorios entra no mesmo
  # bloco - a imagem os entrega em 755, mas nada reparava um
  # 700 vindo de qualquer origem, e sem +x em /opt/propria o
  # sesman nem inicia o Xvnc do usuario comum (errno 13).
  chmod 755 /opt /opt/propria /opt/propria/apps /opt/propria/icones \
    /opt/propria/sistema /opt/propria/sistema/server 2>/dev/null
  # build138 (prova do rig): os ajudantes da sessao sao
  # lancados COMO O USUARIO (python3 /etc/propria/...): com
  # 750/660 de root eles nem sao lidos e a correcao da barra
  # nasce morta. Normaliza a leitura a cada boot, como o
  # restante do bloco faz com os seus arquivos.
  chmod 644 /etc/propria/barra_strut.py /etc/propria/popup_vigia.py 2>/dev/null
  chmod 644 /opt/propria/apps/*.propria /opt/propria/icones/*.png \
    2>/dev/null
  chmod 755 /opt/propria/sistema/server/sessao-remota.sh \
    /opt/propria/propria-c 2>/dev/null
  mkdir -p /var/run/xrdp /var/log
  if ! pgrep -x xrdp-sesman >/dev/null 2>&1; then
    xrdp-sesman
    echo "server: xrdp-sesman iniciado"
  fi
  if ! pgrep -x xrdp >/dev/null 2>&1; then
    xrdp
    echo "server: xrdp ouvindo na porta 3389 (so rede local, pelo firewall)"
    evento "servidor-rdp-ativo: porta 3389"
  fi
fi

# ---------- (d) Nextcloud: escritorio web (melhor esforco) ----------
if [ -d /opt/propria/pacotes-nextcloud ]; then
  if ! apk info -e nextcloud28 >/dev/null 2>&1; then
    echo "server: instalando pacotes do Nextcloud deste boot..."
    if apk add --allow-untrusted --force-non-repository /opt/propria/pacotes-nextcloud/*.apk; then
      evento "servidor-pacotes-instalados: nextcloud28"
    else
      echo "server: ERRO na instalacao dos pacotes do Nextcloud"
    fi
  fi
fi
if apk info -e nextcloud28 >/dev/null 2>&1; then
  NC=/usr/share/webapps/nextcloud
  BASE=$SIS/nextcloud
  # A config do pacote Alpine mora em /etc/nextcloud (o config/
  # do webroot e um link para la). A config persistente fica no
  # disco de dados: /etc/nextcloud vira link para ela a cada boot
  # (o /etc e RAM e o pacote foi recem-instalado).
  if [ -d "$BASE/config" ]; then
    rm -rf /etc/nextcloud
    ln -s "$BASE/config" /etc/nextcloud
  fi
  # O config de fabrica do Alpine aponta o diretorio GRAVAVEL de
  # apps para /var/lib/nextcloud/apps. Sem ele (ou sem ser do
  # nobody, que e quem roda o php-fpm/occ neste desenho), o
  # Nextcloud recusa TUDO com "Environment not properly prepared"
  # (medido no aceite). /var e RAM: recriar a cada boot.
  mkdir -p /var/lib/nextcloud/apps
  chown -R nobody:nogroup /var/lib/nextcloud 2>/dev/null \
    || chown -R nobody /var/lib/nextcloud
  # Autocura: marca sem instalacao real nao vale (a ativacao
  # original podia "concluir" sem gravar a config - ver setup).
  if [ -f "$SIS/nextcloud-ativo" ] && ! grep -q "instanceid" "$BASE/config/config.php" 2>/dev/null; then
    echo "server: marca de ativo sem instalacao real - reativando o Nextcloud"
    rm -f "$SIS/nextcloud-ativo"
  fi
  if [ ! -f "$SIS/nextcloud-ativo" ]; then
    echo "server: primeira ativacao do Nextcloud..."
    if sh "$SRV/nextcloud-setup.sh"; then
      echo "server: Nextcloud instalado"
    else
      echo "server: ERRO na primeira ativacao do Nextcloud (ver acima)"
    fi
  fi
  if [ -f "$SIS/nextcloud-ativo" ]; then
    if ! pgrep -f php-fpm82 >/dev/null 2>&1; then
      php-fpm82 -y "$SRV/php-fpm.conf"
      echo "server: php-fpm82 iniciado (127.0.0.1:9000)"
    fi
    if ! pgrep -f "nginx.*server/nginx.conf" >/dev/null 2>&1; then
      nginx -c "$SRV/nginx.conf"
      sleep 2
    if netstat -ltn 2>/dev/null | grep -q ':8083 '; then
      echo "server: nginx do Nextcloud ouvindo na porta 8083 (so rede local)"
    else
      echo "server: ERRO: nginx do Nextcloud NAO esta ouvindo na 8083"
    fi
      evento "servidor-nextcloud-ativo: porta 8083"
    fi
  fi
fi
echo "=== servidor.sh fim $(date) ==="
