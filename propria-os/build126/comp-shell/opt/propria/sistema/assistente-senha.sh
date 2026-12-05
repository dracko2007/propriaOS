#!/bin/sh
# Propria OS: assistente de primeira inicializacao.
# Como nas distros comuns, nao existe senha de fabrica: na primeira
# inicializacao com um disco de dados, quem esta no console CRIA a
# senha do NAS. Ela vale para todos os servicos de uma vez.
echo ""
echo "=================================================="
echo "  Propria OS - primeira inicializacao"
echo "=================================================="
echo "  Crie a senha do NAS. Ela vale para todos os"
echo "  servicos: usuario 'nas' (arquivos/SMB, FTP, SSH)"
echo "  e usuario 'admin' (painel web e torrent)."
echo ""
while true; do
  printf "  Nova senha: "
  stty -echo 2>/dev/null
  IFS= read -r S1
  stty echo 2>/dev/null
  echo ""
  printf "  Repita a senha: "
  stty -echo 2>/dev/null
  IFS= read -r S2
  stty echo 2>/dev/null
  echo ""
  if [ -z "$S1" ]; then
    echo "  A senha nao pode ser vazia. Tente de novo."
    continue
  fi
  case "$S1" in
    *:*)
      echo "  A senha nao pode conter ':'. Tente de novo."
      continue
      ;;
  esac
  if [ "$S1" != "$S2" ]; then
    echo "  As senhas nao conferem. Tente de novo."
    continue
  fi
  break
done
printf '%s\n' "$S1" | /opt/propria/sistema/aplicar-senha.sh
echo ""
echo "  Senha criada. Guarde-a bem: ela e a chave do NAS."
echo "=================================================="
echo ""
