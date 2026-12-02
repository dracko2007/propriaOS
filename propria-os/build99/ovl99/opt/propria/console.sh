#!/bin/sh
# Propria OS Terminal - console de emergencia (tty1, producao).
#
# Nao ha senha de fabrica (regra do projeto): na PRIMEIRA vez, este
# console pede para CRIAR a senha do root de emergencia; o hash
# (sha512) fica em dados/.config/root.hash (0600) na particao de
# dados e e aplicado ao /etc/shadow a cada boot pelo
# 05-console.start. Sem particao de dados, a senha vale so ate
# desligar (a criacao se repete no proximo boot) - documentado.
# Depois da criacao (e nos boots seguintes), quem responde e o
# login normal do sistema: usuario root + a senha criada.
# A sessao grafica (tela de login RDP) fica no Ctrl+Alt+F7.
HASHARQ=/opt/propria/dados/.config/root.hash
clear 2>/dev/null
echo "=== Propria OS Terminal - console de emergencia ==="
if [ ! -f "$HASHARQ" ]; then
  echo ""
  echo "Primeira utilizacao: crie a senha do root deste console."
  echo "(Ela fica gravada como hash na particao de dados.)"
  while true; do
    printf "Nova senha do root: "
    stty -echo; read S1; stty echo; echo ""
    printf "Repita a senha: "
    stty -echo; read S2; stty echo; echo ""
    if [ -n "$S1" ] && [ "$S1" = "$S2" ]; then break; fi
    echo "Senhas vazias ou diferentes - tente de novo."
  done
  HASH=$(printf '%s' "$S1" | cryptpw -m sha512)
  S1=""; S2=""
  mkdir -p /opt/propria/dados/.config
  printf 'root:%s\n' "$HASH" > "$HASHARQ" 2>/dev/null && chmod 600 "$HASHARQ" 2>/dev/null
  printf 'root:%s\n' "$HASH" | chpasswd -e 2>/dev/null
  echo "Senha criada. A partir de agora, entre como root com ela."
  echo ""
fi
echo "Tela de login grafica: Ctrl+Alt+F7"
exec /sbin/getty 38400 tty1
