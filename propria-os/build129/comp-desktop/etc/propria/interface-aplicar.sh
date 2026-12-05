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
# editar o pcmanfm.conf nao muda o fundo). Para APLICAR o
# Bliss, o caminho e o proprio PCManFM: --set-wallpaper
# manda a instancia viva trocar na hora e persistir no
# desktop-items. Para REMOVER (volta ao UX) nao ha comando
# equivalente: mata-se a instancia com -9 (com TERM ela
# regravaria a config de saida por cima da edicao), edita-se
# o desktop-items e relanca o --desktop.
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

# --- papel de parede do PCManFM ---
CONF_HOME="$HOME"
case "$CONF_HOME" in ""|/) CONF_HOME=/root ;; esac
ITEMS="$CONF_HOME/.config/pcmanfm/default/desktop-items-0.conf"
BLISS=/opt/propria/recursos/wallpapers/bliss.png
if [ "$IFACE" = luna ]; then
  if ! grep -q "^wallpaper=$BLISS" "$ITEMS" 2>/dev/null; then
    if pgrep -f 'pcmanfm --desktop' >/dev/null 2>&1; then
      pcmanfm --set-wallpaper "$BLISS" >/dev/null 2>&1
    elif [ -f "$ITEMS" ]; then
      # Sem instancia viva nao ha corrida de gravacao:
      # edita o arquivo direto, ele vale na proxima subida.
      if grep -q '^wallpaper=' "$ITEMS" 2>/dev/null; then
        sed -i "s|^wallpaper=.*|wallpaper=$BLISS|" "$ITEMS"
      else
        sed -i "s|^\[\*\]|[*]\nwallpaper=$BLISS|" "$ITEMS"
      fi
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
exit 0
