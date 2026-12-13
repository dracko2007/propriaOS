#!/bin/sh
# Prova (b) da frente C: sh -n (dash, mesma familia ash do BusyBox)
# em todos os starters alterados e no marca-boot.sh, e py_compile
# nas duas copias corrigidas do componentes.py.
AQUI=$(dirname "$0")
COMP=$(cd "$AQUI/../../comp-servicos" && pwd)
OVERLAY=$(cd "$AQUI/../../../overlay" && pwd)
FALHA=0
for f in "$COMP"/etc/local.d/*.start "$COMP"/opt/propria/sistema/marca-boot.sh; do
  if sh -n "$f"; then
    echo "ok: sh -n $f"
  else
    echo "FALHA: sh -n $f"
    FALHA=1
  fi
done
for f in "$COMP/opt/propria/sistema/ota/componentes.py" \
         "$OVERLAY/opt/propria/sistema/ota/componentes.py"; do
  if python3 -m py_compile "$f"; then
    echo "ok: py_compile $f"
  else
    echo "FALHA: py_compile $f"
    FALHA=1
  fi
done
[ "$FALHA" = 0 ] && echo "PROVA (b) PASSOU" || echo "PROVA (b) FALHOU"
exit $FALHA
