#!/bin/sh
# build129 (desktop 9.4.21): aplica a INTERFACE escolhida nas
# Configuracoes (dados/.config/ux.conf, chave interface=ux|luna)
# nas pecas que NAO sao do desktop em Propria: o tema do IceWM
# (molduras das janelas) e o papel de parede do PCManFM.
#
# Quem chama: a sessao (desktop_sessao.propria) na subida -
# como as Configuracoes "aplicam" reiniciando a sessao, a
# troca de interface pega este caminho. No boot frio o
# xinitrc acerta o tema do IceWM antes dele subir.
#
# Idempotente: so age quando algo esta fora do lugar.
# A interface de fabrica e a Propria UX - sem a chave no
# ux.conf, nada muda.
#
# O papel de parede mora na config POR MONITOR do PCManFM
# (desktop-items-0.conf, descoberto no aceite da build129:
# editar o pcmanfm.conf nao muda o fundo). Para REMOVER
# (volta ao UX) nao ha comando equivalente: mata-se a
# instancia com -9 (com TERM ela regravaria a config de
# saida por cima da edicao), edita-se o desktop-items e
# relanca o --desktop.
#
# build133 (desktop 9.4.25, Frente F2): o --set-wallpaper NAO
# acerta o MODO de exibicao - e o modo que o PCManFM usa por
# padrao (crop/preencher) CORTA o desenho: o Bliss original
# (1280x800) num painel 1366x768 era ampliado ate cobrir a
# tela e o excedente sumia (queixa do dono no hardware real,
# 2026-12-06). Correcao em duas pecas:
#   1. o bliss.png foi redesenhado na grade nativa 1366x768
#      (mesma composicao medida no arquivo do pacote dele);
#   2. este script agora garante TAMBEM wallpaper_mode=fit
#      (imagem INTEIRA, sem corte, em qualquer resolucao) e
#      desktop_bg=#266cda (o azul do topo do ceu, para as
#      faixas do fit nao virarem tarjas pretas).
# A guarda antiga ("so age se o caminho estiver errado")
# pulava tudo na maquina do dono, onde o caminho ja estava
# certo e o modo errado - por isso a checagem e por chave.
# Aplicar o modo exige editar o desktop-items: com a
# instancia viva usa-se o mesmo caminho provado da remocao
# (mata com -9, edita, relanca).
UXCONF=/opt/propria/dados/.config/ux.conf
IFACE=$(sed -n 's/^interface=//p' "$UXCONF" 2>/dev/null | head -1)
case "$IFACE" in
  luna) TEMA_ICEWM="XP-Luna/default.theme" ;;
  *) IFACE=ux; TEMA_ICEWM="PropriaUX/default.theme" ;;
esac

# --- tema do IceWM ---
PREFS=/etc/icewm/preferences
if [ -f "$PREFS" ] && ! grep -q "^Theme=\"$TEMA_ICEWM\"" "$PREFS" 2>/dev/null; then
  sed -i "s|^Theme=.*|Theme=\"$TEMA_ICEWM\"|" "$PREFS" 2>/dev/null
  # O icewm rele o tema ao reiniciar: --restart pede ao icewm
  # em execucao que se reinicie; o SIGHUP e a reserva.
  icewm --restart >/dev/null 2>&1 || killall -HUP icewm >/dev/null 2>&1
fi

# build139 (desktop 9.4.29): no Luna, a troca em sessao impoe
# tambem a CASCA, nao so o tema: se o icewm-casca.sh mexeu em
# alguma chave (barra do IceWM de volta, regra da barra
# faltando), o icewm reinicia para reler o estado imposto e a
# barra Propria volta a ser a unica barra, sem moldura. Com
# tudo no lugar ele devolve OK e nada reinicia.
if [ "$IFACE" = luna ] && [ -f /etc/propria/icewm-casca.sh ]; then
  CASCA=$(/bin/sh /etc/propria/icewm-casca.sh 2>/dev/null)
  if [ "$CASCA" = "MUDOU" ]; then
    icewm --restart >/dev/null 2>&1 || killall -HUP icewm >/dev/null 2>&1
  fi
fi

# --- papel de parede do PCManFM ---
CONF_HOME="$HOME"
case "$CONF_HOME" in ""|/) CONF_HOME=/root ;; esac
ITEMS="$CONF_HOME/.config/pcmanfm/default/desktop-items-0.conf"
BLISS=/opt/propria/recursos/wallpapers/bliss.png
BG_LUNA=#266cda
# acerta_chave CHAVE VALOR: poe a chave no desktop-items
# (troca a linha se existe; senao insere logo apos o [*]).
acerta_chave() {
  if grep -q "^$1=" "$ITEMS" 2>/dev/null; then
    sed -i "s|^$1=.*|$1=$2|" "$ITEMS"
  elif grep -q '^\[\*\]' "$ITEMS" 2>/dev/null; then
    sed -i "s|^\[\*\]|[*]\n$1=$2|" "$ITEMS"
  fi
}
if [ "$IFACE" = luna ]; then
  if [ -f "$ITEMS" ] && ! { grep -q "^wallpaper=$BLISS" "$ITEMS" 2>/dev/null \
       && grep -q '^wallpaper_mode=fit' "$ITEMS" 2>/dev/null \
       && grep -q "^desktop_bg=$BG_LUNA" "$ITEMS" 2>/dev/null; }; then
    # Algo fora do lugar (caminho, modo ou fundo): com a
    # instancia viva, ela regravaria a config ao sair -
    # mata com -9, edita e relanca, como na remocao.
    if pgrep -f 'pcmanfm --desktop' >/dev/null 2>&1; then
      pkill -9 -f 'pcmanfm --desktop' 2>/dev/null
      sleep 1
      VIVO=1
    else
      VIVO=0
    fi
    acerta_chave wallpaper "$BLISS"
    acerta_chave wallpaper_mode fit
    acerta_chave desktop_bg "$BG_LUNA"
    if [ "$VIVO" = 1 ]; then
      nohup pcmanfm --desktop >/dev/null 2>&1 &
    fi
  fi
else
  if grep -q '^wallpaper=.' "$ITEMS" 2>/dev/null; then
    pkill -9 -f 'pcmanfm --desktop' 2>/dev/null
    sleep 1
    sed -i 's|^wallpaper=.*|wallpaper=|' "$ITEMS"
    nohup pcmanfm --desktop >/dev/null 2>&1 &
  fi
fi

# --- icones da area de trabalho (build131, desktop 9.4.22) ---
# O preview do dono mostra no Luna SO os tres icones XP -
# Meu Computador, Meus Documentos e Lixeira, com destinos
# reais. Os lancadores classicos NAO sao apagados: vao
# para a guarda fora da area de trabalho e voltam inteiros
# na volta ao Propria UX. Arquivos comuns do usuario na
# area de trabalho nao sao tocados em nenhum dos modos -
# so os .desktop do sistema.
#
# Destinos (provados no aceite da build131): as URIs
# computer:/// e trash:/// do PCManFM NAO funcionam nesta
# imagem ("Operation not supported" - sem gvfs para elas).
# Meu Computador abre o PCManFM na raiz do sistema
# (/opt/propria - o mesmo destino do item "Meu Computador"
# do menu Iniciar) e a Lixeira abre a pasta real do lixo
# (Trash/files), criada aqui se ainda nao existir.
#
# build133 (F2): a Lixeira usa icones/luna/lixeira.png,
# desenhado no estilo do conjunto XP - o pacote do dono nao
# traz icone de lixeira e o user-trash do tema do sistema
# (balde escuro) destoava do conjunto colorido do preview.
DESK="$CONF_HOME/Desktop"
GUARDA="$CONF_HOME/.local/share/propria/icones-classicos"
LIXO="$CONF_HOME/.local/share/Trash/files"
if [ -d "$DESK" ]; then
  if [ "$IFACE" = luna ]; then
    mkdir -p "$GUARDA"
    mkdir -p "$LIXO" "$CONF_HOME/.local/share/Trash/info"
    for f in "$DESK"/*.desktop; do
      [ -e "$f" ] || continue
      case "$(basename "$f")" in
        "Meu Computador.desktop"|"Meus Documentos.desktop"|"Lixeira.desktop") ;;
        *) mv "$f" "$GUARDA/" 2>/dev/null ;;
      esac
    done
    cat > "$DESK/Meu Computador.desktop" <<'EOFD'
[Desktop Entry]
Type=Application
Name=Meu Computador
Comment=Discos e dispositivos desta maquina
Exec=pcmanfm /opt/propria
Icon=/opt/propria/icones/luna/gestor.png
Terminal=false
Categories=FileManager;System;
EOFD
    cat > "$DESK/Meus Documentos.desktop" <<'EOFD'
[Desktop Entry]
Type=Application
Name=Meus Documentos
Comment=Os documentos guardados nos dados
Exec=pcmanfm /opt/propria/dados/documentos
Icon=/opt/propria/icones/luna/arquivos.png
Terminal=false
Categories=FileManager;
EOFD
    cat > "$DESK/Lixeira.desktop" <<EOFD
[Desktop Entry]
Type=Application
Name=Lixeira
Comment=O que foi jogado fora
Exec=pcmanfm $LIXO
Icon=/opt/propria/icones/luna/lixeira.png
Terminal=false
Categories=FileManager;System;
EOFD
    chmod +x "$DESK/Meu Computador.desktop" "$DESK/Meus Documentos.desktop" "$DESK/Lixeira.desktop" 2>/dev/null
  else
    rm -f "$DESK/Meu Computador.desktop" "$DESK/Meus Documentos.desktop" "$DESK/Lixeira.desktop"
    if [ -d "$GUARDA" ]; then
      for f in "$GUARDA"/*.desktop; do
        [ -e "$f" ] || continue
        mv "$f" "$DESK/" 2>/dev/null
      done
    fi
  fi
fi
exit 0
