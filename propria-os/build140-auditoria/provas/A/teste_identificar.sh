#!/bin/sh
# Prova do item 2.4: identificar.sh com blkid falso no PATH tem
# de listar as particoes de nvme0n1 (p1/p2), mmcblk0 (p1/p2) e
# sda (regressao do padrao antigo).
AQUI=$(dirname "$0")
FAKE="$AQUI/fakebin"
ID="$AQUI/../../comp-servicos/opt/propria/sistema/instalador/identificar.sh"
falhas=0
for disco in nvme0n1 mmcblk0 sda; do
  saida=$(PATH="$FAKE:$PATH" sh "$ID" "$disco" 2>/dev/null)
  echo "--- $disco ---"
  echo "$saida"
  case "$disco" in
    nvme0n1) esperadas="nvme0n1p1 nvme0n1p2" ;;
    mmcblk0) esperadas="mmcblk0p1 mmcblk0p2" ;;
    sda)     esperadas="sda1 sda2" ;;
  esac
  for e in $esperadas; do
    if echo "$saida" | grep -q "^$e|"; then
      echo "PASS identificar $e listado"
    else
      echo "FAIL identificar $e NAO listado"
      falhas=$((falhas + 1))
    fi
  done
done
# o padrao nvme nao pode vazar para o disco seguinte da lista
saida=$(PATH="$FAKE:$PATH" sh "$ID" nvme0n1 2>/dev/null)
if echo "$saida" | grep -q "mmcblk"; then
  echo "FAIL identificar nvme vazou particao de outro disco"
  falhas=$((falhas + 1))
else
  echo "PASS identificar sem vazamento entre discos"
fi
exit $falhas
